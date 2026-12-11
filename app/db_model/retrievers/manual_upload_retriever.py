from sqlmodel import Session
from sqlmodel import select

from app.db_model.tables.manual_upload import ManualUpload


def retrieve_manual_uploads(session: Session) -> dict[str, ManualUpload]:
    """
    The upload in use per document URL: the latest, since rows are never updated (#104).

    Purpose: the scrape report and `embed-chd-documents-command` read this file instead of
    downloading the URL.
    """
    rows = session.exec(select(ManualUpload).order_by(ManualUpload.uploaded_at)).all()
    return {row.source_url: row for row in rows}
