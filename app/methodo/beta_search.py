"""
Search on the beta site (#108): hybrid keyword + dense search over all documents consulted, with
the query embedded by the pinned arctic build (the server's CPU Ollama), filtered by doc type.
"""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any  # Chroma chunk metadata
from typing import Protocol

from langchain_core.documents import Document

from app.methodo.evidence import DocType
from app.methodo.evidence import FETCH_K
from app.methodo.evidence import HybridRetriever
from app.methodo.evidence import Passage
from app.methodo.evidence import to_passage

DEFAULT_HITS = 20


class Retriever(Protocol):
    def similarity_search(self, query: str, k: int) -> list[Document]: ...


@dataclass(frozen=True)
class SearchHit:
    passage: Passage
    doc_type: DocType
    metadata: dict[str, Any]


def search_documents(retriever: Retriever,
                     query: str,
                     doc_types: set[DocType] | None,
                     k: int = DEFAULT_HITS,
                     ) -> list[SearchHit]:
    """
    The `k` best passages for `query`, of `doc_types` only when given, in rank order.

    Purpose: the search page of the beta site (#108).

    NOTE: the filter applies to the fused top `FETCH_K`, so a rare doc type can return fewer
    than `k` hits.
    """
    if not query.strip():
        return []
    hits = [SearchHit(to_passage(doc.page_content, doc.metadata),
                      DocType(doc.metadata['doc_type']), doc.metadata)
            for doc in retriever.similarity_search(query, k=max(k, FETCH_K))]
    return [hit for hit in hits if doc_types is None or hit.doc_type in doc_types][:k]


@lru_cache(maxsize=1)
def site_retriever(bundle_dir: Path | None) -> HybridRetriever:
    """
    The site's search, opened once per process.

    Purpose: the beta server opens its published bundle read-only (#107); on the laptop, with
    no bundle configured, it searches the live collection and builds the keyword index in
    memory on first use (about a minute).
    """
    from app.methodo.beta_bundle import open_bundle_search
    from app.methodo.chroma import get_create_chroma_vectorstore
    from app.methodo.evidence import KeywordIndex
    from app.methodo.ollama import get_ollama_embeddings
    if bundle_dir is not None:
        return open_bundle_search(bundle_dir, get_ollama_embeddings())
    vectorstore = get_create_chroma_vectorstore()
    return HybridRetriever(vectorstore, KeywordIndex.from_vectorstore(vectorstore))
