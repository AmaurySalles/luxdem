"""Stored per-promise verdicts: one per judged Statement, with the dossiers it rests on."""
from datetime import datetime
from datetime import timezone

from sqlmodel import Field
from sqlmodel import SQLModel

from app.domain_model import StatementAssessment


class StatementVerdict(SQLModel, table=True):
    """Verdict on one Statement: a StatementVerdictResult (verdict_per_promise.analyzer) as JSON."""
    __tablename__ = "statement_verdict"

    id: int | None = Field(default=None, primary_key=True)
    statement_id: int = Field(foreign_key="coalition_statement.id", unique=True, index=True)
    # copied out of result_json so a Topic's verdicts can be counted in SQL
    assessment: StatementAssessment | None = None  # None: the model gave no usable answer
    result_json: str
    model_used: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StatementVerdictDossier(SQLModel, table=True):
    """
    A dossier the verdict found to act on the Statement.

    Purpose: the many-to-many between promises and laws, readable from both sides (the laws
    behind a promise, the promises a law serves).
    """
    __tablename__ = "statement_verdict_dossier"

    statement_verdict_id: int = Field(foreign_key="statement_verdict.id", primary_key=True)
    dossier_id: int = Field(foreign_key="dossier.id", primary_key=True, index=True)
    contribution: str  # what the dossier does for the Statement, with its citations
