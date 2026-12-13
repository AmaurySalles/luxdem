"""
Verdict review before publishing (#108): Darius and Amaury approve, reject or edit each per-law
verdict on the laptop; the beta site shows only approved verdicts whose review still matches
the stored verdict.
"""
import json
from dataclasses import dataclass
from datetime import datetime

from sqlmodel import Session

from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import persist_verdict_review
from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import retrieve_dossier_verdict_by_number  # noqa: E501
from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import retrieve_reviewed_verdicts  # noqa: E501
from app.db_model.tables.dossier import Dossier
from app.db_model.tables.verdict_per_law.dossier_verdict import DossierVerdict
from app.db_model.tables.verdict_per_law.verdict_review import VerdictReview
from app.domain_model import BetaTopic
from app.domain_model import ReviewDecision
from app.methodo.evidence import find_citations
from app.methodo.verdict_per_law.analyzer import LawVerdict


class VerdictNotFoundError(Exception):
    """No stored verdict for the dossier."""

    def __init__(self, dossier_number: str) -> None:
        self.dossier_number = dossier_number
        super().__init__(f"no verdict for dossier {dossier_number}")


class ReviewError(Exception):
    """A reviewer's edit that would publish a claim without its verbatim passage."""

    def __init__(self, dossier_number: str, reason: str,
                 unknown_citations: list[str] | None = None) -> None:
        self.dossier_number = dossier_number
        self.reason = reason
        self.unknown_citations = unknown_citations or []
        super().__init__(f"{dossier_number}: {reason} {self.unknown_citations or ''}".rstrip())


@dataclass(frozen=True)
class PublishedLawVerdict:
    """An approved, current per-law verdict, as the beta site shows it."""
    dossier_number: str
    dossier_title: str
    verdict: LawVerdict  # the reviewer's edit when there is one
    model_used: str  # model@digest/prompt version
    generated_at: datetime
    topics: list[BetaTopic]
    reviewer: str
    reviewed_at: datetime
    edited: bool


def review_law_verdict(session: Session,
                       dossier_number: str,
                       decision: ReviewDecision,
                       reviewer: str,
                       topics: list[BetaTopic] | None = None,
                       edited: LawVerdict | None = None,
                       note: str = '',
                       ) -> VerdictReview:
    """
    Record a reviewer's decision on the stored verdict of `dossier_number`, replacing any
    earlier decision.

    Purpose: the human stop between `monthly-run` and `publish` (#105, #108), run by
    `review-verdict-command` on the laptop.

    NOTE: an edit keeps the verdict's passages and may only cite them, so every published claim
    still points at a verbatim passage the model saw.

    Args:
        session: Active database session (the laptop's master DB).
        dossier_number: The dossier whose verdict is reviewed.
        decision: Approved or rejected.
        reviewer: Who decided (Darius or Amaury).
        topics: The beta topics the verdict is filed under.
        edited: The reviewer's corrected verdict, published instead of the model's.
        note: Free text, kept with the review.

    Raises:
        VerdictNotFoundError: The dossier has no stored verdict.
        ReviewError: `edited` changes the passages or cites one the verdict never saw.
    """
    found = retrieve_dossier_verdict_by_number(session, dossier_number)
    if found is None:
        raise VerdictNotFoundError(dossier_number)
    _, stored = found
    if edited is not None:
        _check_edit(dossier_number, _load(stored), edited)
    return persist_verdict_review(session, VerdictReview(
        dossier_verdict_id=stored.id, decision=decision, reviewer=reviewer,
        verdict_generated_at=stored.generated_at,
        topics=','.join(topic.name for topic in topics or []),
        edited_result_json=edited.model_dump_json() if edited else None, note=note))


def published_law_verdicts(session: Session) -> list[PublishedLawVerdict]:
    """Approved verdicts whose review matches the stored verdict, by dossier number."""
    return [_published(dossier, stored, review)
            for dossier, stored, review in retrieve_reviewed_verdicts(session)
            if _is_live(stored, review)]


def published_law_verdict(session: Session, dossier_number: str) -> PublishedLawVerdict | None:
    """The published verdict of one dossier, None if it has none."""
    return next((_published(dossier, stored, review) for dossier, stored, review
                 in retrieve_reviewed_verdicts(session, dossier_number)
                 if _is_live(stored, review)), None)


def _is_live(stored: DossierVerdict, review: VerdictReview) -> bool:
    return (review.decision is ReviewDecision.Approved
            and review.verdict_generated_at == stored.generated_at)


def _published(dossier: Dossier, stored: DossierVerdict,
               review: VerdictReview) -> PublishedLawVerdict:
    verdict = (LawVerdict.model_validate_json(review.edited_result_json)
               if review.edited_result_json else _load(stored))
    return PublishedLawVerdict(
        dossier_number=dossier.number, dossier_title=dossier.title, verdict=verdict,
        model_used=stored.model_used, generated_at=stored.generated_at,
        topics=[BetaTopic[name] for name in review.topics.split(',') if name],
        reviewer=review.reviewer, reviewed_at=review.reviewed_at,
        edited=review.edited_result_json is not None)


def _load(stored: DossierVerdict) -> LawVerdict:
    return LawVerdict.model_validate(json.loads(stored.result_json))


def _check_edit(dossier_number: str, original: LawVerdict, edited: LawVerdict) -> None:
    if edited.passages != original.passages:
        raise ReviewError(dossier_number, 'an edit must keep the passages the model saw')
    seen = {p.id for p in original.passages}
    unknown = sorted({pid for text in edited.claim_texts() for pid in find_citations(text)}
                     - seen)
    if unknown:
        raise ReviewError(dossier_number, 'the edit cites passages the verdict never saw',
                          unknown)
