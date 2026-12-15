"""
Laws as the front end shows them: a card per dossier in lists, and the law page with its stage
timeline, official facts and votes (`methodo/dossier_record.py`, `methodo/text_stage.py`).
"""
from collections import Counter

from sqlmodel import Session

from app.db_model.retrievers.dossier_retriever import retrieve_dossier_law
from app.db_model.retrievers.dossier_retriever import retrieve_dossiers_by_numbers
from app.db_model.tables.dossier import Dossier
from app.domain_model import BallotKind
from app.domain_model import OnhStance
from app.domain_model import TextStage
from app.domain_model import TrailStep
from app.domain_model import VoteChoice
from app.methodo.dossier_record import BallotRecord
from app.methodo.dossier_record import CHD_DOSSIER_URL
from app.methodo.dossier_record import dossier_record
from app.methodo.dossier_record import DossierRecord
from app.methodo.site_api.common import french_date
from app.methodo.site_api.models import LawCard
from app.methodo.site_api.models import LawDetail
from app.methodo.site_api.models import LawStatement
from app.methodo.site_api.models import LawStep
from app.methodo.site_api.models import OnhStances
from app.methodo.site_api.models import VoteRow
from app.methodo.site_api.models import Votes
from app.methodo.text_stage import text_stage
from app.methodo.verdict_review import published_law_verdict

# Legislative order; lists show the furthest stage first
STAGE_ORDER = (TextStage.Tabled, TextStage.Amended, TextStage.Voted, TextStage.Published)
_VOTE_LABELS = {VoteChoice.Oui: "Pour", VoteChoice.Non: "Contre",
                VoteChoice.Abstention: "Abstention"}
_STAGE_DETAILS = {TextStage.Tabled: "Dépôt à la Chambre",
                  TextStage.Amended: "Amendements au texte",
                  TextStage.Voted: "Vote à la Chambre",
                  TextStage.Published: "Publication au Journal officiel"}


def law_card(number: str, title: str, stage: TextStage | None,
             stage_date: str | None = None) -> LawCard:
    """A card from known facts, for a dossier missing from the DB: stage defaults to tabled."""
    return LawCard(number=number, title=title, stage=stage or TextStage.Tabled,
                   stage_date=stage_date)


def law_cards(session: Session, numbers: list[str]) -> list[LawCard]:
    """
    Cards of the dossiers `numbers` found in the DB, furthest stage first.

    Purpose: the laws of a chapter, of a promise and of the laws list.
    """
    cards = [_card(session, dossier) for dossier in retrieve_dossiers_by_numbers(session, numbers)]
    return sorted(cards, key=lambda card: (-STAGE_ORDER.index(card.stage), card.number))


def build_law_detail(session: Session, dossier: Dossier,
                     statements: list[LawStatement]) -> LawDetail:
    """
    The law page of `dossier`.

    Purpose: GET /api/laws/{number}.

    NOTE: `onh` comes from the dossier's per-law verdict, and only once a reviewer approved it
    (`verdict_review.published_law_verdict`); otherwise it is None.

    Args:
        session: Active database session.
        dossier: The dossier shown.
        statements: The promises whose shown verdict rests on this dossier.
    """
    record = dossier_record(session, dossier)
    stage = text_stage(session, dossier)
    dates = _stage_dates(session, dossier, record)
    reached = STAGE_ORDER.index(stage)
    published = published_law_verdict(session, dossier.number)
    return LawDetail(
        number=dossier.number, title=dossier.title,
        summary=record.summary or "",
        stage=stage,
        steps=[_step(step, i <= reached, dates.get(step)) for i, step in enumerate(STAGE_ORDER)],
        author=dossier.authors or "",
        rapporteur=", ".join(record.rapporteurs) or None,
        commission=", ".join(record.commissions),
        onh=_onh(published.verdict.onh_findings) if published else None,
        statements=statements,
        votes=_votes(record.ballots),
        official_url=CHD_DOSSIER_URL.format(number=dossier.number))


def _step(stage: TextStage, done: bool, day) -> LawStep:
    """
    One step of the timeline.

    NOTE: the front end shows `detail` when it is set, else the date: a reached step with no
    known date says what happened instead.
    """
    if not done:
        return LawStep(stage=stage, done=False, date=None, detail="")
    return LawStep(stage=stage, done=True, date=french_date(day),
                   detail="" if day else _STAGE_DETAILS[stage])


def _card(session: Session, dossier: Dossier) -> LawCard:
    stage = text_stage(session, dossier)
    date = _stage_dates(session, dossier, None).get(stage)
    return law_card(dossier.number, dossier.title, stage, french_date(date))


def _stage_dates(session: Session, dossier: Dossier, record: DossierRecord | None) -> dict:
    """
    Date each stage was reached, when known.

    NOTE: an amended text has no single date: amendments come in several rounds.
    """
    milestones = record.trail.milestones if record else {}
    law = retrieve_dossier_law(session, dossier.id)
    return {key: value for key, value in {
        TextStage.Tabled: dossier.deposit_date or milestones.get(TrailStep.Deposit),
        TextStage.Voted: milestones.get(TrailStep.FirstVote),
        TextStage.Published: ((law.publication_date if law else None)
                              or milestones.get(TrailStep.Publication)),
    }.items() if value}


def _onh(findings: list) -> OnhStances:
    stances = Counter(finding.stance for finding in findings)
    return OnhStances(follows=stances[OnhStance.Follows],
                      contradicts=stances[OnhStance.Contradicts],
                      ignores=stances[OnhStance.NotAddressed])


def _votes(ballots: list[BallotRecord]) -> Votes | None:
    """
    The final vote on the dossier itself, None when there is none.

    NOTE: seats that did not take part are left out of `by_deputy`: the front end shows only
    votes cast.
    """
    final = next((b for b in reversed(ballots) if b.kind is BallotKind.Dossier), None)
    if final is None:
        return None
    by_party = []
    for group, choices in final.by_group.items():
        cast = {choice: n for choice, n in choices.items() if choice in _VOTE_LABELS}
        if not cast:
            continue
        majority = max(cast, key=cast.__getitem__)
        seats = sum(choices.values())
        detail = (f"{cast[majority]} sur {seats} sièges" if len(cast) == 1
                  else ", ".join(f"{n} {_VOTE_LABELS[c].lower()}" for c, n in cast.items()))
        by_party.append(VoteRow(name=group, vote=_VOTE_LABELS[majority], detail=detail))
    by_deputy = [VoteRow(name=f"{seat.deputy} · {seat.political_group}",
                         vote=_VOTE_LABELS[seat.choice], detail=_seat_detail(seat))
                 for seat in final.seats if seat.choice in _VOTE_LABELS]
    return Votes(for_=final.counts.get(VoteChoice.Oui, 0),
                 against=final.counts.get(VoteChoice.Non, 0),
                 abstain=final.counts.get(VoteChoice.Abstention, 0),
                 by_party=by_party, by_deputy=by_deputy)


def _seat_detail(seat) -> str:
    if not seat.owner_known:
        return "Procuration : titulaire inconnu"
    if seat.proxy_holder:
        return f"Par procuration (porteur : {seat.proxy_holder})"
    return "Présent"
