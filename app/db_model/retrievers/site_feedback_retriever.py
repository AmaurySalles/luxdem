"""Writes and reads of readers' feedback from the new front end."""
from sqlmodel import select
from sqlmodel import Session

from app.db_model.tables.site_feedback import SiteFeedback


def persist_site_feedback(session: Session, feedback: SiteFeedback) -> SiteFeedback:
    session.add(feedback)
    session.commit()
    session.refresh(feedback)
    return feedback


def retrieve_site_feedback(session: Session) -> list[SiteFeedback]:
    return list(session.exec(select(SiteFeedback).order_by(SiteFeedback.created_at)).all())
