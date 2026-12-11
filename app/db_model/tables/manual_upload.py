"""
A PDF supplied by hand for a document chd.lu failed to serve (#104), part of the monthly audit
trail (#106). Rows are never updated: the latest row per URL is the file in use.
"""
from datetime import datetime
from datetime import timezone

from sqlmodel import Field
from sqlmodel import SQLModel


class ManualUpload(SQLModel, table=True):
    """
    Who supplied which file for which document, and why.

    NOTE: shown publicly as "source provided manually" wherever the document is cited.
    """
    __tablename__ = "manual_upload"

    id: int | None = Field(default=None, primary_key=True)
    source_url: str = Field(index=True)  # the document's chd.lu URL, as in `dossier_document`
    file: str  # relative to `data/downloads`, e.g. 'manual/8577-02.pdf'
    sha256: str
    reason: str
    uploaded_by: str
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
