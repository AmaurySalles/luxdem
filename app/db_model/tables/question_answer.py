"""Stored answers to citizen questions (#137): one per question, regenerated per model/prompt."""
from datetime import datetime
from datetime import timezone

from sqlmodel import Field
from sqlmodel import SQLModel


class QuestionAnswer(SQLModel, table=True):
    """Answer to one citizen question: a CitedAnswer (methodo.question_answer) as JSON."""
    __tablename__ = "question_answer"

    id: int | None = Field(default=None, primary_key=True)
    question: str = Field(unique=True, index=True)
    result_json: str
    model_used: str  # model, digest and prompt version (`question_answer.ANSWER_VERSION`)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
