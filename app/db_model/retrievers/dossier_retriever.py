from datetime import date
from datetime import datetime
from datetime import timezone

from sqlmodel import Session, select

from app.domain_model import ChdDocumentKind

from app.db_model.tables.dossier import Dossier
from app.db_model.tables.dossier_law import DossierLaw
from app.db_model.tables.dossier_page import DossierDocument
from app.db_model.tables.dossier_summary import DossierSummary


def retrieve_dossiers_by_numbers(session: Session, numbers: list[str]) -> list[Dossier]:
    query = select(Dossier).where(Dossier.number.in_(numbers))
    return list(session.exec(query).all())


def retrieve_dossier_summary(session: Session, dossier_id: int) -> DossierSummary | None:
    query = select(DossierSummary).where(DossierSummary.dossier_id == dossier_id)
    return session.exec(query).first()


def persist_dossier_summary(session: Session, dossier_id: int, summary: str, model_used: str) -> DossierSummary:
    # Replaces a stale summary (other model or digest): one row per document.
    record = retrieve_dossier_summary(session, dossier_id) or DossierSummary(dossier_id=dossier_id)
    record.summary = summary
    record.model_used = model_used
    record.generated_at = datetime.now(timezone.utc)
    session.add(record)
    session.commit()
    session.refresh(record)
    return record


def retrieve_dossiers_filed_since(session: Session, since: date,
                                  types: list[str]) -> list[Dossier]:
    """Dossiers of the given chd.lu types filed on or after `since`."""
    query = select(Dossier).where(Dossier.deposit_date >= since, Dossier.type.in_(types))
    return list(session.exec(query).all())


def persist_dossier_law(session: Session, law: DossierLaw) -> None:
    # Replaces an earlier link: one row per dossier.
    session.merge(law)
    session.commit()


def retrieve_dossier_law(session: Session, dossier_id: int) -> DossierLaw | None:
    return session.get(DossierLaw, dossier_id)


def retrieve_dossier_documents(session: Session, dossier_id: int,
                               kinds: list[ChdDocumentKind]) -> list[DossierDocument]:
    """Documents of these kinds from the dossier's last page scrape."""
    query = (select(DossierDocument)
             .where(DossierDocument.dossier_id == dossier_id, DossierDocument.kind.in_(kinds))
             .order_by(DossierDocument.url))
    return list(session.exec(query).all())
