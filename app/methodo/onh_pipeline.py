"""
Pipeline to download, parse, and embed ONH publications into Chroma.
"""
import hashlib
from pathlib import Path

from ecodev_core import logger_get
from langchain_chroma import Chroma
from sqlmodel import Session

from app.db_model.retrievers.onh_retriever import retrieve_onh_publications
from app.db_model.tables.onh_publication import OnhPublication
from app.methodo.chroma import embed_and_store_in_chroma, get_create_chroma_vectorstore
from app.methodo.main_pipeline import OLLAMA_EMBEDDING_MODEL
from app.methodo.onh_paths import DOWNLOADS_DIR
from app.methodo.onh_paths import resolve_onh_source
from app.methodo.parse_cache import load_cached_chunks
from app.methodo.parse_cache import PARSE_CACHE_DIR
from app.methodo.parse_cache import ParseJob
from app.methodo.parse_cache import save_cached_chunks

log = logger_get(__name__)

# logement-en-chiffre stat-infographic pages produce isolated chunks of raw
# numbers/labels with no sentence structure (~40 words); every prose chunk
# across sampled ONH reports runs 60+ words, so this threshold drops the
# unattributable infographic/front-matter noise while keeping all narrative
# content (see issue #12).
ONH_MIN_CHUNK_WORDS = 50
# The p.4 "LE LOGEMENT en chiffres" cover infographic of each logement-en-chiffre
# issue survives the word floor (~62 words) but Docling scrambles its label/number
# pairing; a wrongly labelled figure is worse than a missing one (see issue #57).
ONH_SKIPPED_HEADINGS = frozenset({"LE LOGEMENT en chiffres"})

COALITION_PDF = DOWNLOADS_DIR / "accord_coalition_2023_2028.pdf"
COALITION_CACHE_KEY = "coalition:accord_coalition_2023_2028"
# Chapters from the agreement's table of contents (SOMMAIRE, p. 2). The parser misses a
# chapter whose title it reads as a subheader: Education (pp. 114-135) came out under
# "Sécurité intérieure" (pp. 111-113), #102.
COALITION_CHAPTERS = frozenset({
    "État moderne", "Politique européenne et étrangère", "Coopération au développement",
    "Défense", "Finances publiques et fiscalité", "Logement",
    "Environnement, biodiversité, climat et énergies renouvelables", "Famille et solidarité",
    "Santé", "Sécurité sociale", "Justice", "Sécurité intérieure",
    "Education, enfance et jeunesse, enseignement supérieur et recherche",
    "Agriculture et viticulture", "Économie", "Énergie", "Tourisme", "Travail", "Culture",
    "Migration", "Vivre-ensemble interculturel", "Égalité des chances",
    "Planification du développement du territoire", "Sports",
})


def onh_pipeline(session: Session,
                 embedding_model: str = OLLAMA_EMBEDDING_MODEL,
                 limit: int | None = None) -> None:
    """Download, parse, and embed all ONH publications that have been scraped."""
    publications = retrieve_onh_publications(session, limit=limit)
    if not publications:
        log.warning("No ONH publications in DB. Run scrape_onh_command first.")
        return

    vectorstore = get_create_chroma_vectorstore(model=embedding_model)

    for pub in publications:
        job = onh_parse_job(pub)
        first_id = hashlib.md5(f"{pub.url}::0".encode()).hexdigest()
        if vectorstore.get(ids=[first_id])["ids"]:
            log.info(f"Already embedded, skipping: {pub.title}")
            continue

        log.info(f"Processing ONH publication: {pub.title}")
        try:
            chunks = job.parse()
            log.info(f"   → {len(chunks)} chunks")
            embed_and_store_in_chroma(chunks, vectorstore)
        except Exception as e:
            log.error(f"Failed to process {pub.title}: {e}")


def onh_parse_job(pub: OnhPublication, onh_dir: Path | None = None) -> ParseJob:
    """
    An ONH publication as a parse job.

    Purpose: single source of ONH parse settings, shared by onh_pipeline and
    stale_chunk_migration so both produce identical chunks.
    """
    return ParseJob(source_url=pub.url, label=f"onh: {pub.title}",
                    source=resolve_onh_source(pub.url, onh_dir),
                    metadata=_get_onh_metadata(pub),
                    min_chunk_words=ONH_MIN_CHUNK_WORDS,
                    skipped_headings=tuple(sorted(ONH_SKIPPED_HEADINGS)))


def coalition_parse_job(pdf_path: Path) -> ParseJob:
    """
    The coalition agreement as a parse job.

    Purpose: parsed on the parse box from the manifest (#71), then read from the parse
    cache by `coalition_agreement_pipeline`.

    NOTE: `COALITION_CACHE_KEY` only keys the cache entry. It is not put in the chunk
    metadata, so the coalition's Chroma chunk ids stay as they were.
    """
    metadata = {
        "doc_type": "coalition",
        "source": "accord_coalition_2023_2028",
        "title": "Accord de coalition 2023-2028",
    }
    # skip the cover page + table of contents (page 3 is where chapters start)
    return ParseJob(source_url=COALITION_CACHE_KEY, label="coalition agreement",
                    source=str(pdf_path), metadata=metadata, content_start_page=3)


def coalition_agreement_pipeline(pdf_path: Path,
                                 cache_dir: Path = PARSE_CACHE_DIR,
                                 embedding_model: str = OLLAMA_EMBEDDING_MODEL) -> None:
    """Embed the coalition agreement PDF into Chroma, parsing it only if not cached."""
    log.info(f"Ingesting coalition agreement: {pdf_path}")
    job = coalition_parse_job(pdf_path)
    fingerprint = job.fingerprint()
    chunks = load_cached_chunks(cache_dir, job.source_url, fingerprint)
    if chunks is None:
        chunks = job.parse()
        save_cached_chunks(cache_dir, job.source_url, job.label, fingerprint, chunks)
    else:
        log.info("   → read from the parse cache")
    log.info(f"   → {len(chunks)} chunks")
    chunks = relabel_coalition_chapters(chunks)
    vectorstore = get_create_chroma_vectorstore(model=embedding_model)
    _delete_coalition_chunks(vectorstore)
    embed_and_store_in_chroma(chunks, vectorstore)
    log.info("Coalition agreement embedded successfully.")


def relabel_coalition_chapters(chunks: list[dict]) -> list[dict]:
    """
    Fix chapter headers after parsing (not in the parser, so the parse cache stays valid): a
    subheader that is a chapter title starts that chapter, which runs until the parser's
    own header changes. Chunks must be in reading order.
    """
    relabelled = []
    parser_header, chapter = None, None
    for chunk in chunks:
        meta = chunk["metadata"]
        if meta.get("header") != parser_header:
            parser_header, chapter = meta.get("header"), meta.get("header")
        subheader = meta.get("subheader")
        if subheader in COALITION_CHAPTERS and subheader != chapter:
            chapter, subheader = subheader, None
        heading_path = " > ".join(h for h in (chapter, subheader) if h) or None
        relabelled.append({**chunk, "metadata": {**meta, "header": chapter, "subheader": subheader,
                                                 "heading_path": heading_path}})
    return relabelled


def _delete_coalition_chunks(vectorstore: Chroma) -> None:
    """Delete existing doc_type="coalition" chunks before re-ingesting."""
    # chunk ids are index-based (not content-hashed), so re-chunking that shifts
    # chunk_index boundaries would otherwise leave stale chunks behind
    existing = vectorstore.get(where={"doc_type": "coalition"})["ids"]
    if existing:
        log.info(f"   → Deleting {len(existing)} existing coalition chunks")
        vectorstore.delete(ids=existing)


def _get_onh_metadata(pub: OnhPublication) -> dict:
    return {
        "doc_type": "onh",
        "onh_id": pub.id,
        "title": pub.title,
        "category": pub.category or "etude",
        "published_date": str(pub.published_date) if pub.published_date else None,
        "source_url": pub.url,
    }
