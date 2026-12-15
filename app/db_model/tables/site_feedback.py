"""Readers' feedback from the new front end ("Signaler un problème" on any page)."""
from datetime import datetime
from datetime import timezone

from sqlmodel import Field
from sqlmodel import SQLModel

from app.domain_model import FeedbackKind


class SiteFeedback(SQLModel, table=True):
    """
    One reader's report on a promise, law or question page, stored for review.

    NOTE: written on the server that serves the site only, like `verdict_feedback`: the
    publish dump leaves it out (`beta_bundle.SERVER_OWNED_TABLES`).
    """
    __tablename__ = "site_feedback"

    id: int | None = Field(default=None, primary_key=True)
    target: str = Field(index=True)  # the page it is about: 'promesse/101', 'loi/8535'
    kind: FeedbackKind
    text: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
