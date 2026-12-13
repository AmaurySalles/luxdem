"""
CHD documents of the first expansion (#87, map #83): avis, amendments, prises de position du
Gouvernement and rapports de commission, plus the texte voté of a dossier voted but not yet
published (#85). Parsed with Docling and embedded next to the dossier's dépôt and law.

Reads the document lists stored by `scrape-dossier-pages-command` (`dossier_document`), not
`resource`, which only holds the first scrape of the 'Documents' block (#89).

NOTE: bulletins de vote are already structured votes (#119) and the dispense du second vote
is a dated activity of the legislative trail, so neither is embedded.
"""
from collections import Counter
from datetime import date
from dataclasses import dataclass
from dataclasses import field
from typing import Any  # chunk metadata, as Chroma stores it

from ecodev_core import logger_get
from langchain_chroma import Chroma
from sqlmodel import Session

from app.db_model.retrievers.dossier_retriever import retrieve_dossier_documents
from app.db_model.retrievers.dossier_retriever import retrieve_dossier_law
from app.db_model.retrievers.manual_upload_retriever import retrieve_manual_uploads
from app.db_model.tables.dossier import Dossier
from app.db_model.tables.dossier_page import DossierDocument
from app.domain_model import ChdDocumentKind
from app.domain_model import upload_date
from app.methodo.chroma import embed_and_store_in_chroma
from app.methodo.chroma import get_create_chroma_vectorstore
from app.methodo.evidence import DocType
from app.methodo.onh_paths import DOWNLOADS_DIR
from app.methodo.parse_cache import load_cached_chunks
from app.methodo.parse_cache import PARSE_CACHE_DIR
from app.methodo.parse_cache import ParseJob
from app.methodo.parse_cache import save_cached_chunks

log = logger_get(__name__)

DOC_TYPE_OF_KIND = {
    ChdDocumentKind.Avis: DocType.AVIS,
    ChdDocumentKind.GovernmentAmendment: DocType.AMENDMENT,
    ChdDocumentKind.ParliamentaryAmendment: DocType.AMENDMENT,
    ChdDocumentKind.GovernmentPosition: DocType.GOVERNMENT_POSITION,
    ChdDocumentKind.CommitteeReport: DocType.COMMITTEE_REPORT,
    ChdDocumentKind.VotedText: DocType.LAW,
}
# `text_source` of a texte voté standing in for an unpublished law; the published law's
# chunks carry `published_law` (law_pipeline)
VOTED_TEXT = "texte_vote"


@dataclass
class ChdDocumentReport:
    embedded: list[str] = field(default_factory=list)
    removed_chunks: int = 0
    failed: dict[str, str] = field(default_factory=dict)


def chd_document_pipeline(session: Session, dossiers: list[Dossier]) -> ChdDocumentReport:
    """
    Embed each dossier's in-scope CHD documents not yet in Chroma, and drop chunks of documents
    no longer on its page (re-uploads get a new URL) or of a texte voté now published.

    Purpose: `embed-chd-documents-command`, after `scrape-dossier-pages-command` and
    `ingest-published-laws-command`.

    NOTE: a document uploaded by hand (#104) is parsed from that file; its chunks keep the
    chd.lu URL as `source_url`.
    """
    vectorstore = get_create_chroma_vectorstore()
    manual = retrieve_manual_uploads(session)
    report = ChdDocumentReport()
    for dossier in dossiers:
        documents = documents_to_embed(session, dossier)
        report.removed_chunks += _remove_stale_chunks(vectorstore, dossier.number,
                                                      {d.url for d in documents})
        for document, doc_ref in with_doc_refs(dossier.number, documents):
            if vectorstore.get(where={"source_url": document.url}, limit=1)["ids"]:
                continue
            label = f"#{dossier.number} {document.label[:80]}"
            try:
                source = (str(DOWNLOADS_DIR / manual[document.url].file)
                          if document.url in manual else document.url)
                chunks = _parse(parse_job(dossier, document, doc_ref, source))
            # Docling raises many unrelated types; one bad PDF must not stop the batch, and
            # every failure is logged and reported (same boundary as the stale-chunk migration)
            except Exception as error:
                log.warning(f"{label}: {error}")
                report.failed[document.url] = str(error)
                continue
            if not chunks:
                report.failed[document.url] = "no text (scan without OCR text?)"
                continue
            log.info(f"{label}: embedding {len(chunks)} chunks")
            embed_and_store_in_chroma(chunks, vectorstore)
            report.embedded.append(document.url)
    return report


def documents_to_embed(session: Session, dossier: Dossier) -> list[DossierDocument]:
    """In-scope documents; the texte voté only while the law is unpublished."""
    is_published = retrieve_dossier_law(session, dossier.id) is not None
    kinds = [kind for kind in DOC_TYPE_OF_KIND
             if not (kind is ChdDocumentKind.VotedText and is_published)]
    return retrieve_dossier_documents(session, dossier.id, kinds)


def with_doc_refs(dossier_number: str, documents: list[DossierDocument],
                  ) -> list[tuple[DossierDocument, str]]:
    """
    Each document with its citation key: `8535-10` from doc number 8535/10, `8535-13-2` for
    the second upload sharing a number, `8535-20260715_TexteVote` without a number.
    """
    by_upload = sorted(documents, key=lambda d: upload_date(d.url) or date.min)
    seen: Counter[str] = Counter()
    refs = []
    for document in by_upload:
        base = (document.doc_number.replace("/", "-") if document.doc_number
                else f"{dossier_number}-{document.url.rsplit('/', 1)[-1].rsplit('.', 1)[0]}")
        seen[base] += 1
        refs.append((document, base if seen[base] == 1 else f"{base}-{seen[base]}"))
    return refs


def chunk_metadata(dossier: Dossier, document: DossierDocument, doc_ref: str) -> dict[str, Any]:
    """
    Chunk metadata of a CHD document (#91): what a citation resolves to, without the DB.

    NOTE: the texte voté is `doc_type: law` with `text_source: texte_vote`, so the verdict's
    enacted-text search finds it; its passages are cited by chunk (`law/8577#3`).
    """
    doc_type = DOC_TYPE_OF_KIND[document.kind]
    return {
        "doc_type": doc_type.value,
        "number": dossier.number,
        "doc_number": document.doc_number,
        "doc_ref": doc_ref,
        "doc_kind": document.kind.value,
        "label": document.label,
        "title": dossier.title,
        "source_url": document.url,
        "text_source": VOTED_TEXT if doc_type is DocType.LAW else None,
    }


def parse_job(dossier: Dossier, document: DossierDocument, doc_ref: str,
              source: str) -> ParseJob:
    """
    A CHD document as a parse job; `source` is its URL or a local copy.

    Purpose: shared by this pipeline and the monthly run's manifest (#105), so the rented
    pod fills the cache entries this pipeline then reads.
    """
    return ParseJob(source_url=document.url, label=document.label, source=source,
                    metadata=chunk_metadata(dossier, document, doc_ref))


def _parse(job: ParseJob) -> list[dict[str, Any]]:
    """Docling chunks of the job, from the parse cache when it holds a valid entry (#46)."""
    fingerprint = job.fingerprint()
    chunks = load_cached_chunks(PARSE_CACHE_DIR, job.source_url, fingerprint)
    if chunks is None:
        chunks = job.parse()
        save_cached_chunks(PARSE_CACHE_DIR, job.source_url, job.label, fingerprint, chunks)
    return chunks


def _remove_stale_chunks(vectorstore: Chroma, dossier_number: str, keep_urls: set[str]) -> int:
    """Delete this dossier's CHD-document chunks whose URL is not in `keep_urls`."""
    chd_doc_types = sorted({t.value for t in DOC_TYPE_OF_KIND.values()} - {DocType.LAW.value})
    where = {"$and": [{"number": dossier_number},
                      {"$or": [{"doc_type": {"$in": chd_doc_types}},
                               {"text_source": VOTED_TEXT}]}]}
    stored = vectorstore.get(where=where, include=["metadatas"])
    stale = [chunk_id for chunk_id, metadata in zip(stored["ids"], stored["metadatas"])
             if metadata["source_url"] not in keep_urls]
    if stale:
        log.info(f"#{dossier_number}: removing {len(stale)} chunks of replaced documents")
        vectorstore.delete(ids=stale)
    return len(stale)
