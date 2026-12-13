"""
Published-law pipeline (#112): link enacted dossiers to their Legilux law, then embed the law
one chunk per article, next to the dossier's dépôt, as `doc_type: law`.

The dépôt shows what was proposed; the law is what passed. Verdicts cite its articles as
`law/<dossier>#<article>`.

`consolidated_law_pipeline` (#140) embeds the current version of the base laws housing
dossiers amend, cited `consolidated_law/<key>#<article>`: an amending law can't say what the
law says now, and citizen questions ask exactly that.
"""
import hashlib
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any  # chunk metadata, as Chroma stores it

import requests
from ecodev_core import logger_get
from langchain_chroma import Chroma
from sqlmodel import Session

from app.db_model.retrievers.dossier_retriever import persist_dossier_law
from app.db_model.tables.dossier import Dossier
from app.db_model.tables.dossier_law import DossierLaw
from app.constants import DATA_DIR
from app.methodo.chroma import embed_and_store_in_chroma
from app.methodo.chroma import get_create_chroma_vectorstore
from app.methodo.evidence import DocType
from app.methodo.legilux import BaseLaw
from app.methodo.legilux import ConsolidatedLaw
from app.methodo.legilux import fetch_cached_xml
from app.methodo.legilux import fetch_current_versions
from app.methodo.legilux import fetch_law_xml
from app.methodo.legilux import HOUSING_BASE_LAWS
from app.methodo.legilux import fetch_published_laws
from app.methodo.legilux import PublishedLaw
from app.methodo.akoma_ntoso import LawArticle
from app.methodo.akoma_ntoso import parse_law_articles

log = logger_get(__name__)

# `text_source` of chunks from the Journal officiel original; the CHD texte voté fallback for
# voted-but-unpublished dossiers comes with the CHD documents (#83 PR B).
PUBLISHED_LAW = "published_law"
CONSOLIDATED_LAW = "consolidated_law"  # `text_source` of a Legilux consolidation (#140)
LEGILUX_CACHE_DIR = DATA_DIR / "downloads" / "legilux"


def published_law_pipeline(session: Session, dossiers: list[Dossier]) -> dict[str, str]:
    """
    Link each dossier to its published law (DB) and embed laws not yet in Chroma.

    Purpose: `ingest-published-laws-command`; re-run to pick up newly published laws.

    Returns:
        Error per dossier number for laws that could not be fetched or parsed.
    """
    by_number = {dossier.number: dossier for dossier in dossiers}
    laws = fetch_published_laws(list(by_number))
    log.info(f"{len(laws)} of {len(dossiers)} dossiers have a published law")
    vectorstore = get_create_chroma_vectorstore()
    failed: dict[str, str] = {}
    for law in laws:
        persist_dossier_law(session, _dossier_law(by_number[law.dossier_number], law))
        if vectorstore.get(ids=[_first_chunk_id(law)])["ids"]:
            log.info(f"Law of dossier #{law.dossier_number} already embedded, skipping")
            continue
        try:
            articles = parse_law_articles(fetch_law_xml(law))
        except (requests.RequestException, ET.ParseError, ValueError) as error:
            log.warning(f"Law of dossier #{law.dossier_number} ({law.eli}): {error}")
            failed[law.dossier_number] = str(error)
            continue
        log.info(f"Embedding {len(articles)} articles of {law.eli} (#{law.dossier_number})")
        embed_and_store_in_chroma(law_chunks(law, articles), vectorstore)
    return failed


def consolidated_law_pipeline(vectorstore: Chroma,
                              bases: tuple[BaseLaw, ...] = HOUSING_BASE_LAWS,
                              cache_dir: Path = LEGILUX_CACHE_DIR,
                              ) -> dict[str, str]:
    """
    Embed the current version of each base law not yet in Chroma, then delete its old one.

    Purpose: `ingest-consolidated-laws-command`, run monthly; a new consolidation has a new
    ELI, so it is embedded under new ids and the previous version's chunks are removed.

    NOTE: a file republished in place under the same ELI is not picked up (rare, #140 research).

    Returns:
        Error per base law key for versions that could not be fetched or parsed.
    """
    failed: dict[str, str] = {}
    for law in fetch_current_versions(bases):
        where = {"$and": [{"doc_type": DocType.CONSOLIDATED_LAW.value},
                          {"law_key": law.base.key}]}
        stored = vectorstore.get(where=where, include=["metadatas"])
        if any(m["source_url"] == law.xml_url for m in stored["metadatas"]):
            log.info(f"{law.base.key}: {law.eli} already embedded")
            continue
        try:
            articles = parse_law_articles(fetch_cached_xml(law.xml_url, cache_dir))
        except (requests.RequestException, ET.ParseError, ValueError) as error:
            log.warning(f"{law.base.key} ({law.eli}): {error}")
            failed[law.base.key] = str(error)
            continue
        chunks = consolidated_law_chunks(law, articles)
        log.info(f"Embedding {len(chunks)} articles of {law.eli} ({law.base.key})")
        embed_and_store_in_chroma(chunks, vectorstore)
        old = [cid for cid, m in zip(stored["ids"], stored["metadatas"])
               if m["source_url"] != law.xml_url]
        if old:
            log.info(f"{law.base.key}: deleting {len(old)} chunks of the previous version")
            vectorstore.delete(ids=old)
    return failed


def consolidated_law_chunks(law: ConsolidatedLaw,
                            articles: list[LawArticle]) -> list[dict[str, Any]]:
    """
    One chunk per article of the current version, under the base's heading filter if any;
    cited `consolidated_law/<key>#<article>`.
    """
    kept = [a for a in articles
            if law.base.heading_filter is None or law.base.heading_filter in a.heading_path]
    return _article_chunks(kept, {
        "doc_type": DocType.CONSOLIDATED_LAW.value,
        "law_key": law.base.key,
        "title": law.base.title,
        "base_eli": law.base.eli,
        "eli": law.eli,
        "source_url": law.xml_url,
        "text_source": CONSOLIDATED_LAW,
        "version_date": law.applicable_from,
    })


def law_chunks(law: PublishedLaw, articles: list[LawArticle]) -> list[dict[str, Any]]:
    """One chunk per article: its chapter heading, then its text; cited by article number."""
    return _article_chunks(articles, {
        "doc_type": DocType.LAW.value,
        "number": law.dossier_number,
        "title": law.title,
        "eli": law.eli,
        "source_url": law.xml_url,
        "text_source": PUBLISHED_LAW,
        "date_document": law.date_document,
        "publication_date": law.publication_date,
        "entry_into_force": law.entry_into_force,
    })


def _article_chunks(articles: list[LawArticle],
                    metadata: dict[str, Any]) -> list[dict[str, Any]]:
    """One chunk per article: its chapter heading, then its text; cited by article number."""
    return [
        {
            "page_content": "\n".join(filter(None, [article.heading_path, article.text])),
            "metadata": {
                **metadata,
                "anchor": article.anchor,
                "heading_path": article.heading_path or None,
                "chunk_index": i,
                "chunk_count": len(articles),
            },
        }
        for i, article in enumerate(articles)
    ]


def _dossier_law(dossier: Dossier, law: PublishedLaw) -> DossierLaw:
    return DossierLaw(dossier_id=dossier.id, eli=law.eli, title=law.title,
                      date_document=law.date_document, publication_date=law.publication_date,
                      entry_into_force=law.entry_into_force)


def _first_chunk_id(law: PublishedLaw) -> str:
    # same ids as embed_and_store_in_chroma: md5(source_url::chunk_index)
    return hashlib.md5(f"{law.xml_url}::0".encode()).hexdigest()
