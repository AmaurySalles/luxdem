"""Reviews of per-law verdicts (#108), with the verdict and dossier each one is about."""
from sqlmodel import select
from sqlmodel import Session

from app.db_model.tables.dossier import Dossier
from app.db_model.tables.verdict_per_law.dossier_verdict import DossierVerdict
from app.db_model.tables.verdict_per_law.verdict_review import VerdictFeedback
from app.db_model.tables.verdict_per_law.verdict_review import VerdictReview


def retrieve_dossier_verdict_by_number(session: Session,
                                       number: str) -> tuple[Dossier, DossierVerdict] | None:
    query = (select(Dossier, DossierVerdict)
             .join(DossierVerdict, DossierVerdict.dossier_id == Dossier.id)
             .where(Dossier.number == number))
    return session.exec(query).first()


def retrieve_reviewed_verdicts(session: Session, number: str | None = None,
                               ) -> list[tuple[Dossier, DossierVerdict, VerdictReview]]:
    """Every reviewed verdict (or the one of dossier `number`), whatever the decision."""
    query = (select(Dossier, DossierVerdict, VerdictReview)
             .join(DossierVerdict, DossierVerdict.dossier_id == Dossier.id)
             .join(VerdictReview, VerdictReview.dossier_verdict_id == DossierVerdict.id))
    if number is not None:
        query = query.where(Dossier.number == number)
    return list(session.exec(query.order_by(Dossier.number)).all())


def retrieve_unreviewed_verdicts(session: Session) -> list[tuple[Dossier, DossierVerdict]]:
    """Verdicts no one has reviewed yet (regenerated ones show through their stale review)."""
    query = (select(Dossier, DossierVerdict)
             .join(DossierVerdict, DossierVerdict.dossier_id == Dossier.id)
             .outerjoin(VerdictReview, VerdictReview.dossier_verdict_id == DossierVerdict.id)
             .where(VerdictReview.id.is_(None))
             .order_by(Dossier.number))
    return list(session.exec(query).all())


def persist_verdict_review(session: Session, review: VerdictReview) -> VerdictReview:
    """Store `review`, replacing an earlier review of the same verdict at the same level."""
    query = select(VerdictReview).where(
        VerdictReview.dossier_verdict_id == review.dossier_verdict_id,
        VerdictReview.level == review.level)
    if (earlier := session.exec(query).first()) is not None:
        session.delete(earlier)
        session.flush()
    session.add(review)
    session.commit()
    session.refresh(review)
    return review


def persist_verdict_feedback(session: Session, feedback: VerdictFeedback) -> VerdictFeedback:
    session.add(feedback)
    session.commit()
    session.refresh(feedback)
    return feedback


def retrieve_verdict_feedback(session: Session) -> list[VerdictFeedback]:
    return list(session.exec(select(VerdictFeedback).order_by(VerdictFeedback.created_at)).all())
