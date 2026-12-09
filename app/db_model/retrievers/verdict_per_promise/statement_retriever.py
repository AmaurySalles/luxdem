"""Reads and writes of coalition Topics, Statements and the verdicts on Statements."""
from datetime import datetime
from datetime import timezone

from sqlmodel import col
from sqlmodel import delete
from sqlmodel import select
from sqlmodel import Session

from app.db_model.tables.verdict_per_promise.coalition_statement import CoalitionStatement
from app.db_model.tables.verdict_per_promise.coalition_statement import CoalitionTopic
from app.db_model.tables.verdict_per_promise.statement_verdict import StatementVerdict
from app.db_model.tables.verdict_per_promise.statement_verdict import StatementVerdictDossier
from app.domain_model import StatementAssessment


def upsert_coalition_topic(session: Session, chapter: str, heading_path: str,
                           position: int) -> CoalitionTopic:
    """The Topic of this heading path, created or moved to its current chapter and position."""
    query = select(CoalitionTopic).where(CoalitionTopic.heading_path == heading_path)
    topic = session.exec(query).first() or CoalitionTopic(heading_path=heading_path,
                                                          chapter=chapter, position=position)
    topic.chapter, topic.position = chapter, position
    session.add(topic)
    session.commit()
    session.refresh(topic)
    return topic


def retrieve_coalition_topics(session: Session,
                              chapters: list[str] | None = None) -> list[CoalitionTopic]:
    """Topics in reading order, of the given chapters or of the whole agreement."""
    query = select(CoalitionTopic).order_by(CoalitionTopic.position)
    if chapters is not None:
        query = query.where(col(CoalitionTopic.chapter).in_(chapters))
    return list(session.exec(query).all())


def retrieve_coalition_statements(session: Session,
                                  topic_ids: list[int] | None = None) -> list[CoalitionStatement]:
    """Statements in Topic then reading order, of the given Topics or of the whole agreement."""
    query = select(CoalitionStatement).order_by(CoalitionStatement.topic_id,
                                                CoalitionStatement.position)
    if topic_ids is not None:
        query = query.where(col(CoalitionStatement.topic_id).in_(topic_ids))
    return list(session.exec(query).all())


def replace_topic_statements(session: Session, topic_id: int,
                             statements: list[CoalitionStatement]) -> None:
    """
    Replace a Topic's Statements in one transaction.

    NOTE: verdicts on the replaced Statements are deleted with them: a verdict is about one
    wording of a Statement and does not carry over to a re-extraction.
    """
    old_ids = [s.id for s in retrieve_coalition_statements(session, [topic_id])]
    verdict_ids = select(StatementVerdict.id).where(
        col(StatementVerdict.statement_id).in_(old_ids))
    session.exec(delete(StatementVerdictDossier).where(
        col(StatementVerdictDossier.statement_verdict_id).in_(verdict_ids)))
    session.exec(delete(StatementVerdict).where(col(StatementVerdict.statement_id).in_(old_ids)))
    session.exec(delete(CoalitionStatement).where(col(CoalitionStatement.topic_id) == topic_id))
    session.add_all(statements)
    session.commit()


def retrieve_statement_verdicts(session: Session,
                                statement_ids: list[int]) -> dict[int, StatementVerdict]:
    """Stored verdict per Statement id, for the Statements that have one."""
    query = select(StatementVerdict).where(col(StatementVerdict.statement_id).in_(statement_ids))
    return {verdict.statement_id: verdict for verdict in session.exec(query).all()}


def persist_statement_verdict(session: Session,
                              statement_id: int,
                              assessment: StatementAssessment | None,
                              result_json: str,
                              model_used: str,
                              contributions: dict[int, str],
                              ) -> StatementVerdict:
    """
    Store a Statement's verdict and its dossier links, replacing an earlier verdict.

    Purpose: last step of `verdict_per_promise.pipeline.statement_verdict_pipeline`.

    Args:
        session: Active database session.
        statement_id: the Statement judged.
        assessment: its assessment; None when the model gave no usable answer.
        result_json: the whole StatementVerdictResult.
        model_used: model, digest and prompt version; another value makes the verdict stale.
        contributions: per dossier id found to act on the Statement, what it contributes.

    Returns:
        The stored verdict.
    """
    record = (retrieve_statement_verdicts(session, [statement_id]).get(statement_id)
              or StatementVerdict(statement_id=statement_id, result_json="", model_used=""))
    record.assessment = assessment
    record.result_json = result_json
    record.model_used = model_used
    record.generated_at = datetime.now(timezone.utc)
    session.add(record)
    session.flush()
    session.exec(delete(StatementVerdictDossier).where(
        col(StatementVerdictDossier.statement_verdict_id) == record.id))
    session.add_all([StatementVerdictDossier(statement_verdict_id=record.id, dossier_id=dossier_id,
                                             contribution=contribution)
                     for dossier_id, contribution in contributions.items()])
    session.commit()
    session.refresh(record)
    return record
