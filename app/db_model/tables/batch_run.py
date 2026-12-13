"""
Audit trail of the monthly runs (#106): each run, its stages, its reviews and what it wrote.
Rows are only added, never updated, so the trail is what happened.
"""
from datetime import datetime
from datetime import timezone

from sqlmodel import Field
from sqlmodel import SQLModel

from app.domain_model.batch_run import ReviewDecision
from app.domain_model.batch_run import ReviewSubject
from app.domain_model.batch_run import RunTrigger
from app.domain_model.batch_run import StageKind


def _now() -> datetime:
    return datetime.now(timezone.utc)


class BatchRun(SQLModel, table=True):
    """One monthly (or manually triggered) run, opened by `monthly-scrape-command`."""
    __tablename__ = "batch_run"

    id: int | None = Field(default=None, primary_key=True)
    month: str = Field(index=True)  # 'YYYY-MM'
    trigger: RunTrigger
    started_at: datetime = Field(default_factory=_now)


class BatchStage(SQLModel, table=True):
    """
    One stage execution: its details as JSON (`ScrapeDetails`, `RunDetails` or
    `PublishDetails`, by `kind`).

    NOTE: a scrape re-check after manual uploads adds another scrape row; the latest counts.
    """
    __tablename__ = "batch_stage"

    id: int | None = Field(default=None, primary_key=True)
    run_id: int = Field(foreign_key="batch_run.id", index=True)
    kind: StageKind
    started_at: datetime
    finished_at: datetime = Field(default_factory=_now)
    details_json: str


class RunReview(SQLModel, table=True):
    """A reviewer's decision on one summary or verdict of a run (Darius or Amaury)."""
    __tablename__ = "run_review"

    id: int | None = Field(default=None, primary_key=True)
    run_id: int = Field(foreign_key="batch_run.id", index=True)
    subject: ReviewSubject
    subject_id: int
    label: str
    decision: ReviewDecision
    reviewer: str
    note: str | None = None
    edited: bool = False
    decided_at: datetime = Field(default_factory=_now)


class RunOutput(SQLModel, table=True):
    """
    A summary or verdict row a run wrote: links each verdict to its run.

    NOTE: a link table, since `dossier_verdict` and the summaries are replaced in place.
    """
    __tablename__ = "run_output"

    run_id: int = Field(foreign_key="batch_run.id", primary_key=True)
    subject: ReviewSubject = Field(primary_key=True)
    subject_id: int = Field(primary_key=True)
