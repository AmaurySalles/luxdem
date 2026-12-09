"""
How far a dossier's text has got (#86), shared by the per-law and per-promise verdicts.
"""
from sqlmodel import Session

from app.db_model.retrievers.dossier_retriever import retrieve_dossier_documents
from app.db_model.retrievers.dossier_retriever import retrieve_dossier_law
from app.db_model.tables.dossier import Dossier
from app.domain_model import ChdDocumentKind
from app.domain_model import TextStage

# Stages whose text is embedded as `doc_type: law`: the published law, else the texte voté
ENACTED_STAGES = frozenset({TextStage.Published, TextStage.Voted})


def text_stage(session: Session, dossier: Dossier) -> TextStage:
    """How far the dossier's text has got, from its stored law and page documents (#86)."""
    if retrieve_dossier_law(session, dossier.id) is not None:
        return TextStage.Published
    kinds = {document.kind for document in retrieve_dossier_documents(
        session, dossier.id, [ChdDocumentKind.VotedText, ChdDocumentKind.GovernmentAmendment,
                              ChdDocumentKind.ParliamentaryAmendment])}
    if ChdDocumentKind.VotedText in kinds:
        return TextStage.Voted
    return TextStage.Amended if kinds else TextStage.Tabled
