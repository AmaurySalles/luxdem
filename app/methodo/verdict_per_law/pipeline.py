"""
Per-law verdicts (demo of 2026-11-27): which coalition commitments each law delivers on.

The law's own summary is the search query: it picks the coalition excerpts and ONH passages
the verdict weighs, so every law gets a verdict, unlike the topic pipeline's top 5.

The verdict also compares the dépôt with the enacted text (#86), from the dossier's amendments,
avis, rapport and prises de position (#87).
"""
from dataclasses import dataclass

from ecodev_core import logger_get
from langchain_chroma import Chroma
from sqlmodel import Session

from app.db_model.retrievers.dossier_retriever import retrieve_dossier_documents
from app.db_model.retrievers.dossier_retriever import retrieve_dossier_law
from app.db_model.retrievers.verdict_per_law.dossier_verdict_retriever import persist_dossier_verdict
from app.db_model.retrievers.verdict_per_law.dossier_verdict_retriever import retrieve_dossier_verdict
from app.db_model.tables.dossier import Dossier
from app.domain_model import ChdDocumentKind
from app.domain_model import TextStage
from app.methodo.chroma import get_create_chroma_vectorstore
from app.methodo.evidence import CHANGE_FOCUS_QUERY
from app.methodo.evidence import DocEvidence
from app.methodo.evidence import DocType
from app.methodo.evidence import retrieve_documents
from app.methodo.evidence import retrieve_dossier_passages
from app.methodo.evidence import retrieve_passages
from app.methodo.evidence import SUMMARY_FOCUS_QUERY
from app.methodo.local_llm import CHAT_MODEL_ID
from app.methodo.local_llm import get_local_llm_client
from app.methodo.main_pipeline import OLLAMA_EMBEDDING_MODEL
from app.methodo.summarizer import get_or_generate_law_summary
from app.methodo.verdict_per_law.analyzer import generate_dossier_verdict
from app.methodo.verdict_per_law.analyzer import LAW_VERDICT_PROMPT_VERSION
from app.methodo.verdict_per_law.analyzer import LawUnderReview

log = logger_get(__name__)

K_LAW_PASSAGES = 8
K_ENACTED_PASSAGES = 6  # articles of the published law (#112), else of the texte voté (#87)
K_COALITION = 6
N_ONH_REPORTS = 3
# Stored as the verdict's model_used: a new model or a new prompt regenerates it
VERDICT_VERSION = f"{CHAT_MODEL_ID}/law-prompt-{LAW_VERDICT_PROMPT_VERSION}"


@dataclass(frozen=True)
class DocumentBudget:
    n_docs: int
    passages_per_doc: int


# Documents of the legislative process the verdict sees, in prompt order (#87)
PROCESS_BUDGETS = {
    DocType.AMENDMENT: DocumentBudget(n_docs=3, passages_per_doc=3),
    DocType.AVIS: DocumentBudget(n_docs=3, passages_per_doc=2),
    # the rapport summarises every amendment round article by article: the widest view of changes
    DocType.COMMITTEE_REPORT: DocumentBudget(n_docs=1, passages_per_doc=8),
    DocType.GOVERNMENT_POSITION: DocumentBudget(n_docs=1, passages_per_doc=2),
}


def dossier_verdict_pipeline(session: Session, dossiers: list[Dossier]) -> None:
    """Verdict for each dossier lacking one from the pinned chat model, stored in the DB."""
    client = get_local_llm_client()
    vectorstore = get_create_chroma_vectorstore(model=OLLAMA_EMBEDDING_MODEL)
    for dossier in dossiers:
        cached = retrieve_dossier_verdict(session, dossier.id)
        if cached and cached.model_used == VERDICT_VERSION:
            log.info(f"Using cached verdict for dossier #{dossier.number}")
            continue
        log.info(f"Generating verdict for dossier #{dossier.number}")
        summary = get_or_generate_law_summary(session, vectorstore, client, dossier)
        law = LawUnderReview(number=dossier.number, title=dossier.title, summary=summary,
                             status=dossier.status.value if dossier.status else "Unknown",
                             text_stage=text_stage(session, dossier))
        onh_docs = retrieve_documents(vectorstore, summary, DocType.ONH, N_ONH_REPORTS)
        verdict = generate_dossier_verdict(
            client, law,
            coalition=retrieve_passages(vectorstore, summary, DocType.COALITION, K_COALITION),
            law_passages=retrieve_dossier_passages(vectorstore, SUMMARY_FOCUS_QUERY,
                                                   dossier.number, K_LAW_PASSAGES),
            enacted_passages=retrieve_dossier_passages(vectorstore, SUMMARY_FOCUS_QUERY,
                                                       dossier.number, K_ENACTED_PASSAGES,
                                                       doc_type=DocType.LAW),
            process_documents=_process_documents(vectorstore, dossier.number),
            onh=[passage for doc in onh_docs for passage in doc.passages],
        )
        persist_dossier_verdict(session, dossier.id, verdict.model_dump_json(), VERDICT_VERSION)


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


def _process_documents(vectorstore: Chroma, dossier_number: str) -> list[DocEvidence]:
    """The dossier's amendments, avis, rapport and prises de position closest to its changes."""
    return [doc for doc_type, budget in PROCESS_BUDGETS.items()
            for doc in retrieve_documents(vectorstore, CHANGE_FOCUS_QUERY, doc_type,
                                          budget.n_docs, budget.passages_per_doc,
                                          where={"number": dossier_number})]
