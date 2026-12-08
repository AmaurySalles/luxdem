"""Stored per-law verdicts: one row per dossier."""
from datetime import datetime
from datetime import timezone

from sqlmodel import select
from sqlmodel import Session

from app.db_model.tables.verdict_per_law.dossier_verdict import DossierVerdict


def retrieve_dossier_verdict(session: Session, dossier_id: int) -> DossierVerdict | None:
    query = select(DossierVerdict).where(DossierVerdict.dossier_id == dossier_id)
    return session.exec(query).first()


def persist_dossier_verdict(session: Session, dossier_id: int, result_json: str,
                            model_used: str) -> DossierVerdict:
    # Replaces an earlier verdict: one row per dossier.
    record = retrieve_dossier_verdict(session, dossier_id) or DossierVerdict(dossier_id=dossier_id)
    record.result_json = result_json
    record.model_used = model_used
    record.generated_at = datetime.now(timezone.utc)
    session.add(record)
    session.commit()
    session.refresh(record)
    return record
