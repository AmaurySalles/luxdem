"""Readers' feedback from the "Signaler un problème" dialog of the front end."""
from sqlmodel import Session

from app.db_model.retrievers.site_feedback_retriever import persist_site_feedback
from app.db_model.tables.site_feedback import SiteFeedback
from app.methodo.site_api.models import FeedbackInput


def record_feedback(session: Session, feedback: FeedbackInput) -> SiteFeedback:
    """
    Store one reader's report for review.

    Purpose: POST /api/feedback. The body is checked by `FeedbackInput` (kind, 4000 characters).
    """
    return persist_site_feedback(session, SiteFeedback(
        target=feedback.target.strip(), kind=feedback.kind, text=feedback.message.strip()))
