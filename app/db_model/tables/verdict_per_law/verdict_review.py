"""
Review of per-law verdicts before the beta publishes them (#108), and testers' feedback on them.
"""
from datetime import datetime
from datetime import timezone

from sqlalchemy import UniqueConstraint
from sqlmodel import Field
from sqlmodel import SQLModel

from app.domain_model import FeedbackKind
from app.domain_model import ReviewDecision
from app.domain_model import ReviewLevel


class VerdictReview(SQLModel, table=True):
    """
    A reviewer's decision on one dossier's verdict at one level, on the laptop (the master
    copy). A verdict has at most one review per level.

    NOTE: the review holds for the verdict generated at `verdict_generated_at` only: a verdict
    regenerated since is unreviewed again, and the site drops it.
    """
    __tablename__ = "verdict_review"
    __table_args__ = (UniqueConstraint("dossier_verdict_id", "level"),)

    id: int | None = Field(default=None, primary_key=True)
    dossier_verdict_id: int = Field(foreign_key="dossier_verdict.id", index=True)
    level: ReviewLevel = ReviewLevel.SourceCheck
    decision: ReviewDecision
    reviewer: str
    organisation: str = ""  # shown with an expert review, e.g. "Observatoire de l'Habitat"
    reviewed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    verdict_generated_at: datetime  # the DossierVerdict.generated_at that was reviewed
    topics: str = ""  # BetaTopic names, comma-separated
    edited_result_json: str | None = None  # the reviewer's corrected LawVerdict, if any
    note: str = ""


class VerdictFeedback(SQLModel, table=True):
    """
    A tester's feedback on a published verdict ("wrong / missing ..."), stored for review.

    NOTE: written on the beta server only: `publish` never ships nor overwrites it.
    """
    __tablename__ = "verdict_feedback"

    id: int | None = Field(default=None, primary_key=True)
    dossier_number: str = Field(index=True)
    tester: str  # AppUser.user
    kind: FeedbackKind
    text: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
