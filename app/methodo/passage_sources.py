"""
Where a cited passage comes from (#108): the title and official URL of its document, so every
citation on the beta site opens the source next to the verbatim passage.
"""
from dataclasses import dataclass
from functools import lru_cache
from typing import Any  # Chroma chunk metadata

from langchain_chroma import Chroma
from sqlmodel import select
from sqlmodel import Session

from app.db_model.tables.onh_publication import OnhPublication
from app.methodo.evidence import DocType

ONH_PUBLICATIONS_URL = 'https://logement.public.lu/fr/observatoire-habitat/publications.html'
LEGILUX_URL = 'https://legilux.public.lu'
COALITION_TITLE = 'Accord de coalition 2023-2028'


@dataclass(frozen=True)
class SourceDocument:
    key: str  # the passage id before '#': `dossier/8535`, `avis/8073-02`, `coalition`
    title: str
    url: str | None  # None: no public URL known


def source_document(key: str,
                    metadata: dict[str, Any] | None,
                    onh_titles: dict[str, str] | None = None,
                    coalition_url: str | None = None,
                    ) -> SourceDocument:
    """
    The document behind doc key `key`, from the metadata of one of its chunks.

    Purpose: the citation links of the beta verdict pages and search results (#108).

    NOTE: ONH reports were ingested from disk, so they link to the ONH publications page; the
    coalition agreement links to config `beta.coalition_url` when set.

    Args:
        key: A doc key (`evidence.doc_key`).
        metadata: Metadata of any chunk of the document; None when it isn't in the collection.
        onh_titles: ONH titles from the DB, by doc key (`onh/<file>`).
        coalition_url: The agreement's official URL.
    """
    if metadata is None:
        return SourceDocument(key, key, None)
    doc_type = DocType(metadata['doc_type'])
    if doc_type is DocType.DOSSIER:
        return SourceDocument(key, f"Dossier {metadata['number']}, document de dépôt : "
                                   f"{metadata.get('title', '')}", metadata.get('source_url'))
    if doc_type is DocType.LAW:
        url = (f"{LEGILUX_URL}/{metadata['eli']}" if metadata.get('eli')
               else metadata.get('source_url'))
        return SourceDocument(key, metadata.get('title', key), url)
    if doc_type is DocType.ONH:
        title = (onh_titles or {}).get(key, metadata.get('title', key))
        return SourceDocument(key, f"Observatoire de l'habitat : {title}", ONH_PUBLICATIONS_URL)
    if doc_type is DocType.COALITION:
        return SourceDocument(key, COALITION_TITLE, coalition_url)
    return SourceDocument(key, metadata.get('label', key), metadata.get('source_url'))


@lru_cache(maxsize=4096)
def chunk_metadata_for(vectorstore: Chroma, key: str) -> dict[str, Any] | None:
    """
    Metadata of one chunk of the document `key`, None if the collection has none.

    NOTE: cached per process: a metadata filter scans the collection (~1-2 s per document in
    the dry run), and a published bundle never changes under a running site.
    """
    doc_type, _, ref = key.partition('/')
    if DocType(doc_type) in (DocType.DOSSIER, DocType.LAW):
        where = {'$and': [{'doc_type': doc_type}, {'number': ref}]}
    elif DocType(doc_type) is DocType.ONH:
        where = {'source_url': key}
    elif DocType(doc_type) is DocType.COALITION:
        where = {'doc_type': doc_type}
    else:
        where = {'$and': [{'doc_type': doc_type}, {'doc_ref': ref}]}
    got = vectorstore.get(where=where, limit=1, include=['metadatas'])
    return got['metadatas'][0] if got['metadatas'] else None


def source_documents(session: Session,
                     vectorstore: Chroma,
                     passage_ids: list[str],
                     coalition_url: str | None = None,
                     known_metadata: dict[str, dict[str, Any]] | None = None,
                     ) -> dict[str, SourceDocument]:
    """
    The source document of each passage id's document, by doc key.

    Purpose: citation links on beta verdict pages and search results (#108).

    Args:
        session: Active database session (ONH titles).
        vectorstore: The collection, to look up a chunk of each document.
        passage_ids: The cited or found passages.
        coalition_url: The agreement's official URL (config `beta.coalition_url`).
        known_metadata: Chunk metadata already at hand, by doc key (search hits): no lookup.
    """
    known_metadata = known_metadata or {}
    keys = sorted({pid.split('#')[0] for pid in passage_ids})
    onh_keys = [key for key in keys if key.startswith(f'{DocType.ONH.value}/')]
    onh_titles = {p.url: p.title for p in session.exec(
        select(OnhPublication).where(OnhPublication.url.in_(onh_keys)))}
    return {key: source_document(key,
                                 known_metadata.get(key) or chunk_metadata_for(vectorstore, key),
                                 onh_titles, coalition_url)
            for key in keys}
