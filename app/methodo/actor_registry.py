"""
Actor registry (#90, roster from #93): actors seeded from CHD open data, gouvernement.lu and
CHD document titles, and the facts about them that need no model.

- Persons: every deputy of CHD open data and every government member, keyed on their chd.lu
  id when the current deputies page lists them, else found by (surname, first name).
- Parties from political groups, committees from their titles, ministries from government
  functions, governments with their coalition parties (`GOVERNMENTS`), and the Conseil d'État,
  chambres professionnelles and other bodies from avis titles.
- Affiliations, dated and sourced: person → party, committee, ministry; party → government.
- Facts: who issued each avis, amendment, prise de position and rapport; each dossier's author
  and rapporteurs.

Actors are never deleted, so their ids stay valid for the fact rows extracted later (#90).
Rerun after each open-data, government or dossier-page import.
"""
from dataclasses import dataclass
from dataclasses import field
from datetime import date

import requests
from bs4 import BeautifulSoup
from ecodev_core import logger_get
from sqlmodel import Session

from app.db_model.inserters.actor_inserters import add_actor_alias
from app.db_model.inserters.actor_inserters import create_actor
from app.db_model.inserters.actor_inserters import mark_actor_resolved
from app.db_model.inserters.actor_inserters import replace_actor_facts
from app.db_model.inserters.actor_inserters import set_actor_chd_deputy_id
from app.db_model.retrievers.actor_retriever import retrieve_actor_aliases
from app.db_model.retrievers.actor_retriever import retrieve_actors
from app.db_model.retrievers.actor_retriever import retrieve_commission_memberships
from app.db_model.retrievers.actor_retriever import retrieve_documents_of_kinds
from app.db_model.retrievers.actor_retriever import retrieve_dossier_commission_titles
from app.db_model.retrievers.actor_retriever import retrieve_dossier_authors
from app.db_model.retrievers.actor_retriever import retrieve_government_mandates
from app.db_model.retrievers.actor_retriever import retrieve_party_statements
from app.db_model.retrievers.actor_retriever import retrieve_rapporteurs
from app.db_model.retrievers.actor_retriever import retrieve_vote_group_spans
from app.db_model.retrievers.chd_opendata_retriever import retrieve_deputies
from app.db_model.tables.actor import Actor
from app.db_model.tables.actor import Affiliation
from app.db_model.tables.actor import DocumentIssuer
from app.db_model.tables.actor import DossierRole
from app.db_model.tables.dossier_page import DossierDocument
from app.domain_model import ActorKind
from app.domain_model import ChdDocumentKind
from app.domain_model import DossierRoleKind
from app.domain_model import upload_date
from app.domain_model.deputy_names import is_same_person
from app.methodo.actor_names import ActorName
from app.methodo.actor_names import author_name
from app.methodo.actor_names import avis_issuer
from app.methodo.actor_names import committee_titles
from app.methodo.actor_names import ministry_name
from app.methodo.actor_names import normalize_alias
from app.methodo.chd_opendata import COMMISSIONS
from app.methodo.chd_opendata import VOTES
from app.methodo.dossier_page import DEPUTY_LINK

log = logger_get(__name__)

DEPUTIES_URL = "https://www.chd.lu/fr/deputies"
_TIMEOUT_S = 30
_NO_GROUP = {"", "null"}
COMMISSIONS_SOURCE = f"CHD open data, dataset {COMMISSIONS.number}"
VOTES_SOURCE = f"CHD open data, dataset {VOTES.number}"
GOVERNMENTS_SOURCE = "https://gouvernement.lu/fr/gouvernement/anciens-membres-gouvernement.html"


@dataclass(frozen=True)
class Government:
    name: str
    start: date
    end: date | None  # None: in office
    parties: tuple[str, ...]


# Coalitions since the oldest dossiers. A reshuffle that keeps the coalition (2025-12-11) is the
# same government.
GOVERNMENTS = (
    Government("Gouvernement Juncker-Asselborn II", date(2009, 7, 23), date(2013, 12, 4),
               ("CSV", "LSAP")),
    Government("Gouvernement Bettel I", date(2013, 12, 4), date(2018, 12, 5),
               ("DP", "LSAP", "déi gréng")),
    Government("Gouvernement Bettel II", date(2018, 12, 5), date(2023, 11, 17),
               ("DP", "LSAP", "déi gréng")),
    Government("Gouvernement Frieden", date(2023, 11, 17), None, ("CSV", "DP")),
)
_GOVERNMENT_KINDS = (ChdDocumentKind.GovernmentAmendment, ChdDocumentKind.GovernmentPosition)
_COMMITTEE_KINDS = (ChdDocumentKind.ParliamentaryAmendment, ChdDocumentKind.CommitteeReport)


@dataclass
class ActorReport:
    created: dict[ActorKind, int] = field(default_factory=dict)
    unresolved_persons: list[str] = field(default_factory=list)
    documents_without_issuer: list[str] = field(default_factory=list)  # URLs
    affiliations: int = 0
    issuers: int = 0
    roles: int = 0


class ActorIndex:
    """
    Actors by alias, created on first sight. Persons are matched on (surname, first name) in
    either order, like vote bulletins (#119); never on surname alone (two Baums, #93).
    """

    def __init__(self, session: Session, report: ActorReport) -> None:
        self._session = session
        self._report = report
        self._aliases = retrieve_actor_aliases(session)
        self._actors = {actor.id: actor for actor in retrieve_actors(session)}
        self._by_chd_id = {a.chd_deputy_id: a.id for a in self._actors.values()
                           if a.chd_deputy_id is not None}
        self._roster_names: dict[int, tuple[str, str]] = {}  # person id -> (surname, first)

    def actor(self, kind: ActorKind, name: str) -> int:
        """Id of the actor `name` refers to, created when no alias matches."""
        alias = normalize_alias(name)
        if alias not in self._aliases:
            self._create(kind, name, alias, is_unresolved=False)
        return self._aliases[alias]

    def roster_person(self, last_name: str, first_name: str) -> int:
        """A person listed by a roster source (CHD open data, gouvernement.lu)."""
        person_id = self.actor(ActorKind.Person, f"{first_name} {last_name}")
        self._roster_names.setdefault(person_id, (last_name, first_name))
        if self._actors[person_id].is_unresolved:  # named before a roster listed them
            mark_actor_resolved(self._session, self._actors[person_id])
        return person_id

    def named_person(self, name: str) -> int:
        """
        A person named in a document or on chd.lu; a new unresolved person when no roster
        person matches, for review.
        """
        alias = normalize_alias(name)
        if alias in self._aliases:
            return self._aliases[alias]
        matches = [person_id for person_id, (last, first) in self._roster_names.items()
                   if is_same_person(name, last, first)]
        if len(matches) == 1:
            add_actor_alias(self._session, alias, matches[0])
            self._aliases[alias] = matches[0]
            return matches[0]
        log.warning(f"Unresolved person {name!r} ({len(matches)} roster matches)")
        self._report.unresolved_persons.append(name)
        return self._create(ActorKind.Person, name, alias, is_unresolved=True).id

    def chd_deputy(self, chd_deputy_id: int, name: str) -> int:
        """The person with this chd.lu id, keying the roster person of that name on it."""
        if chd_deputy_id in self._by_chd_id:
            return self._by_chd_id[chd_deputy_id]
        person_id = self.named_person(name)
        actor = self._actors[person_id]
        if actor.chd_deputy_id is not None:
            log.warning(f"{name!r} has chd.lu id {actor.chd_deputy_id}, page says {chd_deputy_id}")
            return person_id
        set_actor_chd_deputy_id(self._session, actor, chd_deputy_id)
        self._by_chd_id[chd_deputy_id] = person_id
        if name in self._report.unresolved_persons:
            self._report.unresolved_persons.remove(name)  # chd.lu is a roster too
        return person_id

    def _create(self, kind: ActorKind, name: str, alias: str, *, is_unresolved: bool) -> Actor:
        actor = create_actor(self._session, kind, name, alias, is_unresolved=is_unresolved)
        self._actors[actor.id] = actor
        self._aliases[alias] = actor.id
        self._report.created[kind] = self._report.created.get(kind, 0) + 1
        return actor


def parse_current_deputies(html: str) -> dict[int, str]:
    """chd.lu id → name of each deputy on the current deputies page."""
    soup = BeautifulSoup(html, "html.parser")
    deputies = {}
    for link in soup.select('a[href^="/fr/deputy/"]'):
        match = DEPUTY_LINK.match(link["href"])
        name = link.select_one(".h5")
        if match and name:
            deputies[int(match["id"])] = name.get_text(strip=True)
    return deputies


def fetch_current_deputies() -> dict[int, str]:
    """
    The current deputies' chd.lu ids (robots.txt allows `/*/deputy/*`, #93). TLS stays verified
    (system CA bundle, see DECISIONS).
    """
    response = requests.get(DEPUTIES_URL, timeout=_TIMEOUT_S)
    response.raise_for_status()
    return parse_current_deputies(response.text)


def build_actors(session: Session, current_deputies: dict[int, str]) -> ActorReport:
    """
    Add the actors not yet known and replace affiliations, document issuers and dossier roles.

    Purpose: `build-actors-command`, after the open-data, government and dossier-page imports.
    """
    report = ActorReport()
    index = ActorIndex(session, report)
    person_of_deputy = {deputy.id: index.roster_person(deputy.last_name, deputy.first_name)
                        for deputy in retrieve_deputies(session)}
    for chd_deputy_id, name in current_deputies.items():
        index.chd_deputy(chd_deputy_id, name)
    affiliations = [*_party_affiliations(session, index, person_of_deputy),
                    *_committee_affiliations(session, index, person_of_deputy),
                    *_ministry_affiliations(session, index),
                    *_government_affiliations(index)]
    for title in retrieve_dossier_commission_titles(session):
        index.actor(ActorKind.Committee, title)
    issuers = _document_issuers(session, index, report)
    roles = _dossier_roles(session, index, person_of_deputy)
    replace_actor_facts(session, affiliations, issuers, roles)
    report.affiliations, report.issuers, report.roles = len(affiliations), len(issuers), len(roles)
    return report


def _party_affiliations(session: Session, index: ActorIndex,
                        person_of_deputy: dict[int, int]) -> list[Affiliation]:
    """
    Person → party: the span of their commission roles (dataset 104) and of their votes
    (dataset 109) for each group, and the party their official biography states.
    """
    spans: dict[tuple[int, str], list[date | None]] = {}
    for membership in retrieve_commission_memberships(session):
        if membership.political_group in _NO_GROUP:
            continue
        key = (person_of_deputy[membership.deputy_id], membership.political_group)
        start, end = spans.get(key, [membership.role_start, membership.role_end])
        spans[key] = [min(start, membership.role_start),
                      None if end is None or membership.role_end is None
                      else max(end, membership.role_end)]
    affiliations = [Affiliation(member_id=person_id, group_id=index.actor(ActorKind.Party, group),
                                valid_from=start, valid_to=end, source=COMMISSIONS_SOURCE)
                    for (person_id, group), (start, end) in spans.items()]
    affiliations += [Affiliation(member_id=person_of_deputy[span.deputy_id],
                                 group_id=index.actor(ActorKind.Party, span.political_group),
                                 valid_from=span.first_day, valid_to=span.last_day,
                                 source=VOTES_SOURCE)
                     for span in retrieve_vote_group_spans(session)
                     if span.political_group not in _NO_GROUP]
    affiliations += [Affiliation(member_id=index.roster_person(s.last_name, s.first_name),
                                 group_id=index.actor(ActorKind.Party, s.party),
                                 source=f"{s.source_url} : « {s.quote} »")
                     for s in retrieve_party_statements(session)]
    return affiliations


def _committee_affiliations(session: Session, index: ActorIndex,
                            person_of_deputy: dict[int, int]) -> list[Affiliation]:
    """Person → committee: each dated role of dataset 104."""
    return [Affiliation(member_id=person_of_deputy[m.deputy_id],
                        group_id=index.actor(ActorKind.Committee, m.commission_title),
                        role=m.role, valid_from=m.role_start, valid_to=m.role_end,
                        source=COMMISSIONS_SOURCE)
            for m in retrieve_commission_memberships(session)]


def _ministry_affiliations(session: Session, index: ActorIndex) -> list[Affiliation]:
    """Person → ministry: each government function that runs one, from gouvernement.lu."""
    affiliations = []
    for mandate in retrieve_government_mandates(session):
        ministry = ministry_name(mandate.function)
        person_id = index.roster_person(mandate.last_name, mandate.first_name)
        if ministry is None:
            continue
        affiliations.append(Affiliation(member_id=person_id,
                                        group_id=index.actor(ActorKind.Ministry, ministry),
                                        role=mandate.function, valid_from=mandate.start,
                                        valid_to=mandate.end, source=mandate.source_url))
    return affiliations


def _government_affiliations(index: ActorIndex) -> list[Affiliation]:
    """Party → government: the coalition parties of each government in `GOVERNMENTS`."""
    return [Affiliation(member_id=index.actor(ActorKind.Party, party),
                        group_id=index.actor(ActorKind.Government, government.name),
                        valid_from=government.start, valid_to=government.end,
                        source=GOVERNMENTS_SOURCE)
            for government in GOVERNMENTS for party in government.parties]


def government_on(day: date) -> Government | None:
    """The government in office on `day`: the later one on the day of a change."""
    return next((g for g in reversed(GOVERNMENTS)
                 if g.start <= day and (g.end is None or day < g.end)), None)


def _issuer_names(document: DossierDocument) -> list[ActorName]:
    """Who issued a document, from its kind, title and upload date; empty when unknown."""
    if document.kind is ChdDocumentKind.Avis:
        return [avis_issuer(document.label)]
    if document.kind in _GOVERNMENT_KINDS:
        day = upload_date(document.url)
        government = government_on(day) if day else None
        return [ActorName(ActorKind.Government, government.name)] if government else []
    return [ActorName(ActorKind.Committee, title) for title in committee_titles(document.label)]


def _document_issuers(session: Session, index: ActorIndex,
                      report: ActorReport) -> list[DocumentIssuer]:
    kinds = [ChdDocumentKind.Avis, *_GOVERNMENT_KINDS, *_COMMITTEE_KINDS]
    issuers: dict[tuple[int, str, int], DocumentIssuer] = {}
    for document in retrieve_documents_of_kinds(session, kinds):
        names = _issuer_names(document)
        if not names:
            report.documents_without_issuer.append(document.url)
        for name in names:
            actor_id = index.actor(name.kind, name.name)
            issuers[(document.dossier_id, document.url, actor_id)] = DocumentIssuer(
                dossier_id=document.dossier_id, url=document.url, actor_id=actor_id)
    return list(issuers.values())


def _dossier_roles(session: Session, index: ActorIndex,
                   person_of_deputy: dict[int, int]) -> list[DossierRole]:
    """Authors and rapporteurs from the dossier's chd.lu page."""
    roles: dict[tuple[int, int, DossierRoleKind], DossierRole] = {}
    for author in retrieve_dossier_authors(session):
        name = author_name(author.name)
        if author.chd_deputy_id is not None:
            actor_id = index.chd_deputy(author.chd_deputy_id, author.name)
        elif name.kind is ActorKind.Person:
            actor_id = index.named_person(name.name)
        else:
            actor_id = index.actor(name.kind, name.name)
        roles[(author.dossier_id, actor_id, DossierRoleKind.Author)] = DossierRole(
            dossier_id=author.dossier_id, actor_id=actor_id, role=DossierRoleKind.Author)
    for rapporteur in retrieve_rapporteurs(session):
        person_id = (person_of_deputy[rapporteur.deputy_id] if rapporteur.deputy_id
                     else index.named_person(rapporteur.name))
        roles[(rapporteur.dossier_id, person_id, DossierRoleKind.Rapporteur)] = DossierRole(
            dossier_id=rapporteur.dossier_id, actor_id=person_id, role=DossierRoleKind.Rapporteur)
    return list(roles.values())
