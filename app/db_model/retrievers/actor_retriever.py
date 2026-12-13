"""
Read operations for the actor registry (#90): existing actors, and the roster and document
rows actors are built from.
"""
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func
from sqlmodel import col
from sqlmodel import Session
from sqlmodel import select

from app.db_model.tables.actor import Actor
from app.db_model.tables.actor import ActorAlias
from app.db_model.tables.actor import DocumentIssuer
from app.db_model.tables.actor import DossierRole
from app.db_model.tables.chd_opendata import Ballot
from app.db_model.tables.chd_opendata import CommissionMembership
from app.db_model.tables.chd_opendata import SeatVote
from app.db_model.tables.dossier_page import DossierAuthor
from app.db_model.tables.dossier_page import DossierCommission
from app.db_model.tables.dossier_page import DossierDocument
from app.db_model.tables.dossier_page import DossierRapporteur
from app.db_model.tables.government import GovernmentMandate
from app.db_model.tables.government import PartyStatement
from app.domain_model import ChdDocumentKind


@dataclass(frozen=True)
class GroupSpan:
    """The first and last day a deputy cast a vote for a political group (dataset 109)."""
    deputy_id: int
    political_group: str
    first_day: date
    last_day: date


def retrieve_actor_aliases(session: Session) -> dict[str, int]:
    return {row.alias: row.actor_id for row in session.exec(select(ActorAlias)).all()}


def retrieve_actors(session: Session) -> list[Actor]:
    return list(session.exec(select(Actor)).all())


def retrieve_commission_memberships(session: Session) -> list[CommissionMembership]:
    return list(session.exec(select(CommissionMembership)).all())


def retrieve_vote_group_spans(session: Session) -> list[GroupSpan]:
    """Per deputy and group, the span of their votes cast for it."""
    query = (select(SeatVote.cast_by_id, SeatVote.political_group,
                    func.min(Ballot.held_at), func.max(Ballot.held_at))
             .join(Ballot, col(Ballot.id) == SeatVote.ballot_id)
             .group_by(SeatVote.cast_by_id, SeatVote.political_group))
    return [GroupSpan(deputy_id, group, first.date(), last.date())
            for deputy_id, group, first, last in session.exec(query).all()]


def retrieve_government_mandates(session: Session) -> list[GovernmentMandate]:
    return list(session.exec(select(GovernmentMandate)).all())


def retrieve_party_statements(session: Session) -> list[PartyStatement]:
    return list(session.exec(select(PartyStatement)).all())


def retrieve_dossier_commission_titles(session: Session) -> set[str]:
    return set(session.exec(select(DossierCommission.commission_title)).all())


def retrieve_documents_of_kinds(session: Session,
                                kinds: list[ChdDocumentKind]) -> list[DossierDocument]:
    """Documents of these kinds across all dossiers, from their last page scrape."""
    query = select(DossierDocument).where(col(DossierDocument.kind).in_(kinds))
    return list(session.exec(query).all())


def retrieve_rapporteurs(session: Session) -> list[DossierRapporteur]:
    return list(session.exec(select(DossierRapporteur)).all())


def retrieve_dossier_authors(session: Session) -> list[DossierAuthor]:
    return list(session.exec(select(DossierAuthor)).all())


def retrieve_dossier_roles(session: Session, dossier_id: int) -> list[tuple[DossierRole, Actor]]:
    """A dossier's authors and rapporteurs, as the actor registry resolved them (#150)."""
    query = (select(DossierRole, Actor).join(Actor, Actor.id == DossierRole.actor_id)
             .where(DossierRole.dossier_id == dossier_id).order_by(Actor.canonical_name))
    return list(session.exec(query).all())


def retrieve_issued_documents(session: Session,
                              dossier_id: int) -> list[tuple[DossierDocument, Actor]]:
    """A dossier's documents with their issuers (avis, amendments, prises de position, #150)."""
    query = (select(DossierDocument, Actor)
             .join(DocumentIssuer, (DocumentIssuer.dossier_id == DossierDocument.dossier_id)
                   & (DocumentIssuer.url == DossierDocument.url))
             .join(Actor, Actor.id == DocumentIssuer.actor_id)
             .where(DossierDocument.dossier_id == dossier_id)
             .order_by(DossierDocument.doc_number, DossierDocument.url))
    return list(session.exec(query).all())
