"""Reads and writes of stored answers to citizen questions (#137)."""
from datetime import datetime
from datetime import timezone

from sqlmodel import select
from sqlmodel import Session

from app.db_model.tables.question_answer import QuestionAnswer


def retrieve_question_answer(session: Session, question: str) -> QuestionAnswer | None:
    """The stored answer to this exact question text, if any."""
    return session.exec(select(QuestionAnswer).where(QuestionAnswer.question == question)).first()


def persist_question_answer(session: Session, question: str, result_json: str,
                            model_used: str) -> QuestionAnswer:
    """
    Store the answer to a question, replacing an earlier one.

    Purpose: last step of `answer-question-command`; the stored answer is what reviewers
    check and the beta site shows.
    """
    record = (retrieve_question_answer(session, question)
              or QuestionAnswer(question=question, result_json="", model_used=""))
    record.result_json = result_json
    record.model_used = model_used
    record.generated_at = datetime.now(timezone.utc)
    session.add(record)
    session.commit()
    session.refresh(record)
    return record
