"""
Verdict review before publishing (#108), at two levels: the team checks each claim against
its sources, then the topic's observatory (housing: ONH) reviews it as an expert. The beta site
shows a verdict approved at either level, labelled with the deepest one, while its review still
matches the stored verdict and no current review rejects it.
"""
import json
from dataclasses import dataclass
from datetime import datetime
from itertools import groupby

from sqlmodel import Session

from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import persist_verdict_review
from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import retrieve_dossier_verdict_by_number  # noqa: E501
from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import retrieve_reviewed_verdicts  # noqa: E501
from app.db_model.tables.dossier import Dossier
from app.db_model.tables.verdict_per_law.dossier_verdict import DossierVerdict
from app.db_model.tables.verdict_per_law.verdict_review import VerdictReview
from app.domain_model import BetaTopic
from app.domain_model import ReviewDecision
from app.domain_model import ReviewLevel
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
    level: ReviewLevel  # the deepest level approved
    reviewer: str  # of that level
    organisation: str  # of that level, empty for the team
    reviewed_at: datetime
    edited: bool


def review_law_verdict(session: Session,
                       dossier_number: str,
                       decision: ReviewDecision,
                       reviewer: str,
                       topics: list[BetaTopic] | None = None,
                       edited: LawVerdict | None = None,
                       note: str = '',
                       *,
                       level: ReviewLevel = ReviewLevel.SourceCheck,
                       organisation: str = '',
                       ) -> VerdictReview:
    """
    Record a reviewer's decision on the stored verdict of `dossier_number` at `level`,
    replacing any earlier decision at that level.

    Purpose: the human stop between `monthly-run` and `publish` (#105, #108), run by
    `review-verdict-command` on the laptop.

    NOTE: an edit keeps the verdict's passages and may only cite them, so every published claim
    still points at a verbatim passage the model saw.

    Args:
        session: Active database session (the laptop's master DB).
        dossier_number: The dossier whose verdict is reviewed.
        decision: Approved or rejected.
        reviewer: Who decided.
        topics: The beta topics the verdict is filed under.
        edited: The reviewer's corrected verdict, published instead of the model's.
        note: Free text, kept with the review.
        level: Source check (the team) or expert review (the observatory).
        organisation: The reviewer's organisation, shown with an expert review.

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
        dossier_verdict_id=stored.id, level=level, decision=decision, reviewer=reviewer,
        organisation=organisation, verdict_generated_at=stored.generated_at,
        topics=','.join(topic.name for topic in topics or []),
        edited_result_json=edited.model_dump_json() if edited else None, note=note))


def published_law_verdicts(session: Session) -> list[PublishedLawVerdict]:
    """Published verdicts (see the module docstring), by dossier number."""
    return _published_verdicts(retrieve_reviewed_verdicts(session))


def published_law_verdict(session: Session, dossier_number: str) -> PublishedLawVerdict | None:
    """The published verdict of one dossier, None if it has none."""
    return next(iter(_published_verdicts(retrieve_reviewed_verdicts(session, dossier_number))),
                None)


def _published_verdicts(rows: list[tuple[Dossier, DossierVerdict, VerdictReview]],
                        ) -> list[PublishedLawVerdict]:
    published = []
    for _, group in groupby(rows, key=lambda row: row[0].number):  # rows come by number
        rows_of_dossier = list(group)
        dossier, stored, _ = rows_of_dossier[0]
        current = [review for _, _, review in rows_of_dossier
                   if review.verdict_generated_at == stored.generated_at]
        if current and all(r.decision is ReviewDecision.Approved for r in current):
            published.append(_published(dossier, stored, current))
    return published


def _published(dossier: Dossier, stored: DossierVerdict,
               current: list[VerdictReview]) -> PublishedLawVerdict:
    """`current`: the approved reviews of the stored verdict, one per level."""
    deepest_first = sorted(current, key=lambda r: list(ReviewLevel).index(r.level), reverse=True)
    deepest = deepest_first[0]
    edit = next((r.edited_result_json for r in deepest_first if r.edited_result_json), None)
    topics = next((r.topics for r in deepest_first if r.topics), '')
    return PublishedLawVerdict(
        dossier_number=dossier.number, dossier_title=dossier.title,
        verdict=LawVerdict.model_validate_json(edit) if edit else _load(stored),
        model_used=stored.model_used, generated_at=stored.generated_at,
        topics=[BetaTopic[name] for name in topics.split(',') if name],
        level=deepest.level, reviewer=deepest.reviewer, organisation=deepest.organisation,
        reviewed_at=deepest.reviewed_at, edited=edit is not None)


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
