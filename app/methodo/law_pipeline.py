"""
Published-law pipeline (#112): link enacted dossiers to their Legilux law, then embed the law
one chunk per article, next to the dossier's dépôt, as `doc_type: law`.

The dépôt shows what was proposed; the law is what passed. Verdicts cite its articles as
`law/<dossier>#<article>`.
"""
import hashlib
import xml.etree.ElementTree as ET
from typing import Any  # chunk metadata, as Chroma stores it

import requests
from ecodev_core import logger_get
from sqlmodel import Session

from app.db_model.retrievers.dossier_retriever import persist_dossier_law
from app.db_model.tables.dossier import Dossier
from app.db_model.tables.dossier_law import DossierLaw
from app.methodo.chroma import embed_and_store_in_chroma
from app.methodo.chroma import get_create_chroma_vectorstore
from app.methodo.evidence import DocType
from app.methodo.legilux import fetch_law_xml
from app.methodo.legilux import fetch_published_laws
from app.methodo.legilux import PublishedLaw
from app.methodo.parsing.akoma_ntoso import LawArticle
from app.methodo.parsing.akoma_ntoso import parse_law_articles

log = logger_get(__name__)

# `text_source` of chunks from the Journal officiel original; the CHD texte voté fallback for
# voted-but-unpublished dossiers comes with the CHD documents (#83 PR B).
PUBLISHED_LAW = "published_law"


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


def law_chunks(law: PublishedLaw, articles: list[LawArticle]) -> list[dict[str, Any]]:
    """One chunk per article: its chapter heading, then its text; cited by article number."""
    metadata = {
        "doc_type": DocType.LAW.value,
        "number": law.dossier_number,
        "title": law.title,
        "eli": law.eli,
        "source_url": law.xml_url,
        "text_source": PUBLISHED_LAW,
        "date_document": law.date_document,
        "publication_date": law.publication_date,
        "entry_into_force": law.entry_into_force,
    }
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
