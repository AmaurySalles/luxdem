"""
Official facts about a dossier for its beta verdict page (#150): who tabled it, who reported on
it, who issued each avis, amendment and prise de position, and how every deputy voted, proxies
attributed. Each fact links the official document it comes from.

NOTE: deterministic facts only, read from chd.lu pages, CHD open data and vote bulletins. No
model-extracted position: each would be a claim about a named person to review (after the beta).
"""
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePosixPath

from sqlmodel import Session

from app.db_model.retrievers.actor_retriever import retrieve_dossier_roles
from app.db_model.retrievers.actor_retriever import retrieve_issued_documents
from app.db_model.retrievers.chd_opendata_retriever import retrieve_dossier_vote_bulletins
from app.db_model.tables.dossier import Dossier
from app.domain_model import BallotKind
from app.domain_model import ChdDocumentKind
from app.domain_model import DossierRoleKind
from app.domain_model import VoteStage
from app.methodo.authors import AuthorProfile
from app.methodo.chd_opendata import VOTES
from app.methodo.dossier_record import BallotRecord
from app.methodo.dossier_record import CHD_DOSSIER_URL
from app.methodo.dossier_record import dossier_record

VOTES_DATASET_URL = f'https://data.public.lu/fr/datasets/{VOTES.slug}/'
# '20260715_BulletinVoteSepare_2.pdf' -> date and kind; the counter doesn't say which ballot
_BULLETIN_NAME = re.compile(r'^(\d{8})_Bulletin([A-Za-z]+?)(?:_\d+)?\.pdf$')
# File-name kind -> ballot kind: older uploads name a dossier's first vote 'Vote'
_FILE_KINDS = {'Vote': 'Vote', 'PremierVote': 'Vote', 'SecondVote': 'SecondVote',
               'VoteSepare': 'VoteSepare', 'Amendement': 'Amendement'}


@dataclass(frozen=True)
class BallotKey:
    """What tells a dossier's ballots apart, to find each one's bulletin."""
    ballot_id: int
    label: str
    held_at: datetime
    stage: VoteStage
    kind: BallotKind


@dataclass(frozen=True)
class IssuedDocument:
    label: str  # '8535/10 - Avis du Conseil d'État'
    kind: ChdDocumentKind
    url: str  # the PDF on chd.lu
    issuers: list[str]


@dataclass(frozen=True)
class SourcedBallot:
    record: BallotRecord
    bulletin_url: str | None  # None: no bulletin, or none told apart from another ballot's


@dataclass(frozen=True)
class DossierFacts:
    dossier_url: str  # the chd.lu page: source of authors, rapporteurs and documents
    authors: list[str]
    author_profile: AuthorProfile | None  # functions and party at deposit, with sources
    rapporteurs: list[str]
    documents: list[IssuedDocument]
    ballots: list[SourcedBallot]
    votes_source_url: str  # the CHD open data dataset of every seat's vote


def dossier_facts(session: Session, dossier: Dossier) -> DossierFacts:
    """
    The official facts of `dossier`, each with its source.

    Purpose: the 'who and how they voted' section of a beta verdict page (#150).
    """
    record = dossier_record(session, dossier)
    roles = retrieve_dossier_roles(session, dossier.id)
    issuers: dict[str, list[str]] = defaultdict(list)
    documents = {}
    for document, actor in retrieve_issued_documents(session, dossier.id):
        documents[document.url] = document
        issuers[document.url].append(actor.canonical_name)
    keys = [BallotKey(i, b.label, b.held_at, b.stage, b.kind) for i, b in enumerate(record.ballots)]
    bulletins = match_bulletins(keys, retrieve_dossier_vote_bulletins(session, dossier.id))
    return DossierFacts(
        dossier_url=CHD_DOSSIER_URL.format(number=dossier.number),
        authors=[actor.canonical_name for role, actor in roles
                 if role.role is DossierRoleKind.Author],
        author_profile=record.author,
        rapporteurs=[actor.canonical_name for role, actor in roles
                     if role.role is DossierRoleKind.Rapporteur],
        documents=[IssuedDocument(d.label, d.kind, url, issuers[url])
                   for url, d in documents.items()],
        ballots=[SourcedBallot(b, bulletins.get(i)) for i, b in enumerate(record.ballots)],
        votes_source_url=VOTES_DATASET_URL,
    )


def match_bulletins(ballots: list[BallotKey], bulletin_urls: list[str]) -> dict[int, str]:
    """
    The bulletin URL of each ballot it surely documents, by ballot id.

    Purpose: link each vote on a verdict page to its official bulletin (#150).

    NOTE: a bulletin's file name gives only a date and a kind ('20260715_BulletinVoteSepare.pdf'),
    and the date is the upload's, not always the vote's. A bulletin is matched when it is the
    only one of its kind in the dossier and so is the ballot, or else when exactly one ballot
    and one bulletin share that kind and date. Anything else (two amendments the same day)
    stays unlinked rather than guessed.
    """
    bulletins: list[tuple[str, str, str]] = []  # (date, kind, url)
    for url in bulletin_urls:
        if match := _BULLETIN_NAME.match(PurePosixPath(url).name):
            bulletins.append((match.group(1), _FILE_KINDS.get(match.group(2)), url))
    keyed = [(f'{b.held_at:%Y%m%d}', _ballot_kind(b), b.ballot_id) for b in ballots
             if _ballot_kind(b) is not None]
    by_kind = _unique_pairs([(kind, i) for _, kind, i in keyed],
                            [(kind, url) for _, kind, url in bulletins])
    by_day_and_kind = _unique_pairs([((day, kind), i) for day, kind, i in keyed],
                                    [((day, kind), url) for day, kind, url in bulletins])
    return by_day_and_kind | by_kind


def _unique_pairs(ballots: list[tuple[object, int]],
                  bulletins: list[tuple[object, str]]) -> dict[int, str]:
    """Ballot id -> bulletin URL for each key held by exactly one ballot and one bulletin."""
    ballot_ids: dict[object, list[int]] = defaultdict(list)
    for key, ballot_id in ballots:
        ballot_ids[key].append(ballot_id)
    urls: dict[object, list[str]] = defaultdict(list)
    for key, url in bulletins:
        urls[key].append(url)
    return {ids[0]: urls[key][0] for key, ids in ballot_ids.items()
            if len(ids) == 1 and len(urls.get(key, [])) == 1}


def _ballot_kind(ballot: BallotKey) -> str | None:
    """The bulletin kind that documents this ballot; None for motions and résolutions."""
    if 'vote séparé' in ballot.label.casefold():
        return 'VoteSepare'
    if ballot.kind is BallotKind.Amendement:
        return 'Amendement'
    if ballot.kind is not BallotKind.Dossier:
        return None
    return 'SecondVote' if ballot.stage is VoteStage.SecondVote else 'Vote'
