"""
Laws (dossiers) for the public read API: the housing list and any dossier's page.

NOTE: the list is the housing dossiers (sent to the Commission du Logement) plus those a
shown Logement verdict rests on; a page is served for any dossier with a summary, so
search never links to a missing page (Darius, 2026-12-15). Pages carry official facts only;
the ONH box comes from the per-law verdict, and only when it passes the automatic check.
"""
from collections import Counter

from sqlmodel import select
from sqlmodel import Session

from app.db_model.retrievers.verdict_per_law.dossier_verdict_retriever import retrieve_dossier_verdict  # noqa: E501
from app.db_model.tables.dossier import Dossier
from app.db_model.tables.dossier_page import DossierCommission
from app.domain_model import BallotKind
from app.domain_model import OnhStance as OnhStanceValue
from app.domain_model import TextStage
from app.domain_model import TrailStep
from app.domain_model import VoteChoice
from app.domain_model.read_api import LawCard
from app.domain_model.read_api import LawDetail
from app.domain_model.read_api import LawStep
from app.domain_model.read_api import LinkedStatement
from app.domain_model.read_api import OnhStance
from app.domain_model.read_api import VoteRow
from app.domain_model.read_api import Votes
from app.methodo.dossier_record import BallotRecord
from app.methodo.dossier_record import dossier_record
from app.methodo.dossier_record import DossierRecord
from app.methodo.read_api.auto_check import law_check
from app.methodo.read_api.promises import ANALYSED_CHAPTER
from app.methodo.read_api.promises import ListedStatement
from app.methodo.read_api.promises import statement_title
from app.methodo.read_api.promises import sub_topic_name
from app.methodo.text_stage import text_stage
from app.methodo.verdict_per_law.analyzer import LawVerdict

HOUSING_COMMISSION = "Commission du Logement%"  # also "… et de l'Aménagement du territoire"
_STAGE_ORDER = list(TextStage)[::-1]  # TextStage lists publié first
_MILESTONES = {TextStage.Tabled: TrailStep.Deposit, TextStage.Voted: TrailStep.FirstVote,
               TextStage.Published: TrailStep.Publication}
_STEP_DETAILS = {TextStage.Tabled: "Dépôt à la Chambre des Députés",
                 TextStage.Amended: "Amendements du Gouvernement ou de la Chambre",
                 TextStage.Voted: "Vote à la Chambre des Députés",
                 TextStage.Published: "Publication au Journal officiel (Legilux)"}
_VOTE_LABELS = {VoteChoice.Oui: "Pour", VoteChoice.Non: "Contre",
                VoteChoice.Abstention: "Abstention"}


def housing_dossiers(session: Session) -> list[Dossier]:
    query = (select(Dossier).join(DossierCommission, DossierCommission.dossier_id == Dossier.id)
             .where(DossierCommission.commission_title.ilike(HOUSING_COMMISSION))
             .distinct().order_by(Dossier.number))
    return list(session.exec(query).all())


def law_list(session: Session, statements: list[ListedStatement]) -> list[LawCard]:
    """Housing dossiers and the dossiers shown verdicts rest on, newest number first."""
    numbers = {d.number for d in housing_dossiers(session)}
    numbers |= {c.number for s in statements if s.shown for c in s.result.dossiers}
    dossiers = session.exec(select(Dossier).where(Dossier.number.in_(numbers))).all()
    return sorted((law_card(session, d) for d in dossiers), key=lambda c: c.number, reverse=True)


def law_card(session: Session, dossier: Dossier, record: DossierRecord | None = None) -> LawCard:
    stage = text_stage(session, dossier)
    record = record or dossier_record(session, dossier)
    milestone = _MILESTONES.get(stage)
    when = record.trail.milestones.get(milestone) if milestone else None
    return LawCard(number=dossier.number, title=dossier.title, stage=stage,
                   stage_date=when.isoformat() if when else None)


def law_detail(session: Session, number: str,
               statements: list[ListedStatement]) -> LawDetail | None:
    """The law page of dossier `number`, None if it is unknown or has no summary."""
    dossier = session.exec(select(Dossier).where(Dossier.number == number)).first()
    if dossier is None:
        return None
    record = dossier_record(session, dossier)
    if not record.summary:
        return None
    card = law_card(session, dossier, record)
    return LawDetail(
        number=dossier.number, title=dossier.title, summary=record.summary, stage=card.stage,
        steps=_steps(record, card.stage),
        author=_author(record),
        rapporteur=record.rapporteurs[0] if record.rapporteurs else None,
        commission=record.commissions[0] if record.commissions else "",
        onh=_onh(session, dossier),
        statements=[LinkedStatement(id=s.statement.id, title=statement_title(s.statement),
                                    chapter=ANALYSED_CHAPTER,
                                    sub_topic=sub_topic_name(s.sub_topic))
                    for s in statements
                    if s.shown and number in {c.number for c in s.result.dossiers}],
        votes=_votes(record.ballots), official_url=record.chd_url)


def _author(record: DossierRecord) -> str:
    """The deposit's author; empty when the parsed name is a page artefact ('2\\n Auteurs')."""
    name = record.author.name if record.author else ""
    return "" if any(c.isdigit() or c == "\n" for c in name) else name.strip()


def _steps(record: DossierRecord, stage: TextStage) -> list[LawStep]:
    reached = _STAGE_ORDER.index(stage)
    steps = []
    for index, step_stage in enumerate(_STAGE_ORDER):
        milestone = _MILESTONES.get(step_stage)
        when = record.trail.milestones.get(milestone) if milestone else None
        steps.append(LawStep(stage=step_stage, done=index <= reached,
                             date=when.isoformat() if when else None,
                             detail=_STEP_DETAILS[step_stage]))
    return steps


def _onh(session: Session, dossier: Dossier) -> OnhStance | None:
    stored = retrieve_dossier_verdict(session, dossier.id)
    if stored is None:
        return None
    verdict = LawVerdict.model_validate_json(stored.result_json)
    if not verdict.onh_findings or law_check(verdict):
        return None
    stances = Counter(f.stance for f in verdict.onh_findings)
    return OnhStance(follows=stances[OnhStanceValue.Follows],
                     contradicts=stances[OnhStanceValue.Contradicts],
                     ignores=stances[OnhStanceValue.NotAddressed])


def _votes(ballots: list[BallotRecord]) -> Votes | None:
    """The latest ballot on the dossier itself, by party and by deputy."""
    on_dossier = [b for b in ballots if b.kind is BallotKind.Dossier]
    if not on_dossier:
        return None
    ballot = max(on_dossier, key=lambda b: b.held_at)
    by_party = [VoteRow(name=group, vote=_majority(counts), detail=_count_detail(counts))
                for group, counts in sorted(ballot.by_group.items())]
    by_deputy = [VoteRow(name=seat.deputy, vote=_VOTE_LABELS[seat.choice],
                         detail=seat.political_group
                         + (f", procuration à {seat.proxy_holder}" if seat.proxy_holder else ""))
                 for seat in sorted(ballot.seats, key=lambda s: s.deputy)
                 if seat.choice in _VOTE_LABELS]
    return Votes(for_=ballot.counts.get(VoteChoice.Oui, 0),
                 against=ballot.counts.get(VoteChoice.Non, 0),
                 abstain=ballot.counts.get(VoteChoice.Abstention, 0),
                 by_party=by_party, by_deputy=by_deputy)


def _majority(counts: dict[VoteChoice, int]) -> str:
    cast = {choice: counts.get(choice, 0) for choice in _VOTE_LABELS}
    return _VOTE_LABELS[max(cast, key=lambda choice: cast[choice])]


def _count_detail(counts: dict[VoteChoice, int]) -> str:
    return (f"{counts.get(VoteChoice.Oui, 0)} pour, {counts.get(VoteChoice.Non, 0)} contre, "
            f"{counts.get(VoteChoice.Abstention, 0)} abstention(s)")
