"""
Write operations on manual uploads (#104).
"""
from sqlmodel import Session

from app.db_model.tables.manual_upload import ManualUpload


def insert_manual_upload(session: Session, upload: ManualUpload) -> ManualUpload:
    """Add one audit row; an earlier upload of the same URL stays, superseded."""
    session.add(upload)
    session.commit()
    session.refresh(upload)
    return upload
