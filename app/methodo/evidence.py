"""
Evidence retrieval for summaries and verdicts (#101): verbatim passages with stable ids.

- Search is grouped by document: one long law can't fill every slot (all 10 chunks of
  "mobilisation des terrains à bâtir" came from 8082, #100).
- Each passage has an id the verdict cites (`dossier/8589#42`, `onh/note-38.pdf#3`,
  `coalition#120`, `law/8535#12`, `avis/8535-10#3`); `find_citations` checks a verdict's
  citations against the passages it saw.
- A chunk's `anchor` metadata, when set, replaces its chunk index in the id: published laws
  have no pages, so they are cited by article (#112).
- `HybridRetriever` adds keyword search (BM25) to the dense one, so exact legal terms
  ("1731", "garantie locative") are found (#139).
"""
import json
import re
import sqlite3
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any
from typing import Protocol

from langchain_chroma import Chroma
from langchain_core.documents import Document
from pydantic import BaseModel

FETCH_K = 100  # chunks per doc type before grouping: 50 gave only 5 laws for building land (#100)
PASSAGES_PER_DOC = 4
# Summaries are cached once per document, so they focus on the beta's scope (housing, #100)
# rather than on one topic.
# Cover infographics of 'Le logement en chiffres' (#57): numbers stripped of their charts, one
# chunk per issue. Left out of evidence until #74 drops them at parse time.
_SKIPPED_HEADING = "LE LOGEMENT en chiffres"
SUMMARY_FOCUS_QUERY = ("politique du logement : logements abordables, terrains à bâtir et "
                       "aménagement du territoire, aides au logement, loyers et "
                       "fiscalité immobilière")
# Searches a dossier's amendments, avis and rapport for how and why its text changed (#86)
CHANGE_FOCUS_QUERY = ("modifications du projet de loi : dispositions ajoutées, supprimées, "
                      "renforcées ou affaiblies par amendement, oppositions formelles du Conseil "
                      "d'État et raisons des modifications")
_CITATION = re.compile(r"\[([^\[\]]*#\d+[^\[\]]*)\]")
_SENTENCE_END = re.compile(r"(?<=[.!?\]])\s+(?=[A-ZÀ-Ý«\"])")
MAX_IDS_PER_SENTENCE = 3  # more is "citation dumping": unreviewable (#103 round 1)
RRF_K = 60  # reciprocal rank fusion constant (Cormack et al. 2009)
_WORD = re.compile(r"\w+")


class Retriever(Protocol):
    """Chroma's `similarity_search` without filters: the vectorstore or `HybridRetriever`."""

    def similarity_search(self, query: str, k: int) -> list[Document]: ...


class DocType(Enum):
    DOSSIER = "dossier"
    ONH = "onh"
    COALITION = "coalition"
    LAW = "law"  # the published law of an enacted dossier (#112), else its texte voté (#83)
    # CHD documents of the first expansion (#87), keyed by doc number: `avis/8535-10`
    AVIS = "avis"
    AMENDMENT = "amendment"
    GOVERNMENT_POSITION = "government_position"
    COMMITTEE_REPORT = "committee_report"
    # Current version of a base law (#140), keyed by a slug: `consolidated_law/code-civil`
    CONSOLIDATED_LAW = "consolidated_law"


# Doc types of one dossier's legislative process, keyed by its `number` metadata
_DOSSIER_DOC_TYPES = {DocType.DOSSIER, DocType.LAW, DocType.AVIS, DocType.AMENDMENT,
                      DocType.GOVERNMENT_POSITION, DocType.COMMITTEE_REPORT}


class Passage(BaseModel):
    id: str
    text: str


class DocEvidence(BaseModel):
    key: str
    metadata: dict[str, Any]
    passages: list[Passage]


def doc_key(metadata: dict[str, Any]) -> str:
    """
    Chunk's document key: `dossier/<number>`, `law/<number>`, `onh/<file>`, `coalition`,
    `consolidated_law/<law_key>`, or `<doc_type>/<doc_ref>` for CHD documents (`avis/8535-10`).
    """
    doc_type = DocType(metadata["doc_type"])
    if doc_type in (DocType.DOSSIER, DocType.LAW):
        return f"{doc_type.value}/{metadata['number']}"
    if doc_type is DocType.ONH:
        # pre-fix chunks carry absolute file:// urls, post-fix ones `onh/<file>`
        return f"onh/{Path(metadata['source_url']).name}"
    if doc_type is DocType.COALITION:
        return doc_type.value
    if doc_type is DocType.CONSOLIDATED_LAW:
        return f"{doc_type.value}/{metadata['law_key']}"
    return f"{doc_type.value}/{metadata['doc_ref']}"


def to_passage(text: str, metadata: dict[str, Any]) -> Passage:
    anchor = metadata.get("anchor", metadata["chunk_index"])
    return Passage(id=f"{doc_key(metadata)}#{anchor}", text=text)


def retrieve_documents(vectorstore: Chroma, query: str, doc_type: DocType, n_docs: int,
                       passages_per_doc: int = PASSAGES_PER_DOC,
                       fetch_k: int = FETCH_K,
                       where: dict[str, Any] | None = None) -> list[DocEvidence]:
    """
    Top `n_docs` distinct documents for `query`, each with its best passages, in rank order.

    `where` narrows the search with one more Chroma condition, e.g. the dossier numbers a
    per-promise verdict may count (`{"number": {"$in": [...]}}`).
    """
    doc_filter: dict[str, Any] = {"doc_type": doc_type.value}
    hits = vectorstore.similarity_search(
        query, k=fetch_k, filter={"$and": [doc_filter, where]} if where else doc_filter)
    return group_by_document(hits, n_docs, passages_per_doc)


def _dossier_of(metadata: dict[str, Any]) -> str | None:
    """
    The number of the dossier a chunk's document belongs to; None for ONH, the coalition
    agreement and consolidated laws, which belong to no dossier.
    """
    if DocType(metadata["doc_type"]) in _DOSSIER_DOC_TYPES:
        return str(metadata["number"])
    return None


def group_by_document(hits: list[Document], n_docs: int,
                      passages_per_doc: int = PASSAGES_PER_DOC, *,
                      docs_per_dossier: int | None = None) -> list[DocEvidence]:
    """
    The first `n_docs` distinct documents of ranked `hits`, each with its best passages, and at
    most `docs_per_dossier` documents of one dossier when given.

    Purpose: one long law can't fill every slot (#100), nor one dossier's avis and amendments
    (7642 took the whole top 10, #141). Used by `retrieve_documents` (one doc type) and by
    citizen answers over the hybrid ranking of all documents consulted (#137).
    """
    docs: dict[str, DocEvidence] = {}
    per_dossier: Counter[str] = Counter()
    for hit in hits:
        if _SKIPPED_HEADING in (hit.metadata.get("heading_path") or ""):
            continue
        key = doc_key(hit.metadata)
        if key not in docs:
            dossier = _dossier_of(hit.metadata)
            if len(docs) == n_docs or (docs_per_dossier is not None and dossier is not None
                                       and per_dossier[dossier] == docs_per_dossier):
                continue
            if dossier is not None:
                per_dossier[dossier] += 1
            docs[key] = DocEvidence(key=key, metadata=hit.metadata, passages=[])
        if len(docs[key].passages) < passages_per_doc:
            docs[key].passages.append(to_passage(hit.page_content, hit.metadata))
    return list(docs.values())


def retrieve_passages(vectorstore: Chroma, query: str, doc_type: DocType, k: int) -> list[Passage]:
    return _search_passages(vectorstore, query, {"doc_type": doc_type.value}, k)


def retrieve_dossier_passages(vectorstore: Chroma, query: str, dossier_number: str,
                              k: int, doc_type: DocType = DocType.DOSSIER) -> list[Passage]:
    """The `k` passages of one dossier's dépôt (or its published law) closest to `query`."""
    where = {"$and": [{"doc_type": doc_type.value}, {"number": dossier_number}]}
    return _search_passages(vectorstore, query, where, k)


def _search_passages(vectorstore: Chroma, query: str, where: dict[str, Any],
                     k: int) -> list[Passage]:
    hits = vectorstore.similarity_search(query, k=k, filter=where)
    return [to_passage(hit.page_content, hit.metadata) for hit in hits]


def find_citations(text: str) -> list[str]:
    """Passage ids cited as `[id]` or `[id1; id2]` in `text`, in order of appearance."""
    return [part.strip() for group in _CITATION.findall(text)
            for part in re.split(r"[;,]", group) if "#" in part]


def split_sentences(text: str) -> list[str]:
    """Sentences of `text`, split after `.`, `!`, `?` or a citation's `]`."""
    return [s for s in _SENTENCE_END.split(text) if s.strip()]


def split_citations(text: str) -> list[str | list[str]]:
    """
    `text` cut into plain strings and citation groups (the ids of one `[id; id]`), in order.

    Purpose: the beta site renders each group as links to its verbatim passages (#108).
    """
    parts: list[str | list[str]] = []
    position = 0
    for match in _CITATION.finditer(text):
        ids = [part.strip() for part in re.split(r"[;,]", match.group(1)) if "#" in part]
        if text[position:match.start()]:
            parts.append(text[position:match.start()])
        parts.append(ids)
        position = match.end()
    if text[position:]:
        parts.append(text[position:])
    return parts


def find_overcited_sentences(text: str, max_ids: int = MAX_IDS_PER_SENTENCE) -> list[str]:
    """Sentences of `text` citing more than `max_ids` passage ids."""
    return [sentence for sentence in split_sentences(text)
            if len(find_citations(sentence)) > max_ids]


@dataclass(frozen=True)
class Chunk:
    id: str  # Chroma id
    text: str
    metadata: dict[str, Any]

    def to_document(self) -> Document:
        return Document(page_content=self.text, metadata=self.metadata)


class KeywordIndex:
    """
    BM25 keyword search over chunk texts, in a SQLite FTS5 table.

    Purpose: the lexical half of `HybridRetriever` (#139). Dense search misses exact legal
    terms: "état des lieux" as a question ranked 8535 at 70 (#136). The beta server opens a
    file built once at publish (#107) instead of rebuilding it at startup (72 s).

    NOTE: accents are folded ("etat" finds "état"); words are not stemmed.
    """

    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db

    @classmethod
    def build(cls, chunks: Iterable[Chunk], path: Path | None = None) -> "KeywordIndex":
        """
        Index `chunks` in memory, or into a new file at `path` (replacing any existing one).

        Purpose: in memory for the laptop's harness (#139); into a file shipped in the beta
        bundle (#107), which the server reopens with `open`.
        """
        if path is None:
            return cls(cls._fill(sqlite3.connect(":memory:", check_same_thread=False), chunks))
        partial = path.with_name(f"{path.name}.partial")
        partial.unlink(missing_ok=True)
        cls._fill(sqlite3.connect(partial), chunks).close()
        partial.replace(path)  # a crash mid-build never leaves a half index at `path`
        return cls.open(path)

    @classmethod
    def open(cls, path: Path) -> "KeywordIndex":
        """The index built at `path` by `build`, read-only."""
        if not path.is_file():
            raise FileNotFoundError(f"no keyword index at {path}")
        return cls(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True,
                                   check_same_thread=False))

    @classmethod
    def from_vectorstore(cls, vectorstore: Chroma, path: Path | None = None) -> "KeywordIndex":
        """Index every chunk of the collection (~110k chunks: about a minute)."""
        got = vectorstore.get(include=["documents", "metadatas"])
        return cls.build((Chunk(i, t, m) for i, t, m in
                          zip(got["ids"], got["documents"], got["metadatas"])), path)

    @staticmethod
    def _fill(db: sqlite3.Connection, chunks: Iterable[Chunk]) -> sqlite3.Connection:
        db.execute("CREATE VIRTUAL TABLE chunks USING fts5(id UNINDEXED, text, "
                   "metadata UNINDEXED, tokenize='unicode61 remove_diacritics 2')")
        db.executemany("INSERT INTO chunks VALUES (?, ?, ?)",
                       ((c.id, c.text, json.dumps(c.metadata)) for c in chunks))
        db.commit()
        return db

    def chunk_count(self) -> int:
        """Chunks indexed: checked against the collection's count when a bundle is verified."""
        return self._db.execute("SELECT count(*) FROM chunks").fetchone()[0]

    def search(self, query: str, k: int) -> list[Chunk]:
        """The `k` chunks with the best BM25 score for any word of `query`."""
        words = {w.lower() for w in _WORD.findall(query)}
        if not words:
            return []
        # each word quoted: FTS5 operators (NOT, OR, *, :) in a question are plain words
        match = " OR ".join(f'"{w}"' for w in sorted(words))
        rows = self._db.execute("SELECT id, text, metadata FROM chunks WHERE chunks MATCH ? "
                                "ORDER BY bm25(chunks) LIMIT ?", (match, k))
        return [Chunk(i, t, json.loads(m)) for i, t, m in rows]


def fuse_rankings(rankings: Iterable[list[str]], rrf_k: int = RRF_K) -> list[str]:
    """Ids ordered by reciprocal rank fusion of `rankings`; ties keep first-seen order."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, cid in enumerate(ranking, 1):
            scores[cid] = scores.get(cid, 0.0) + 1 / (rrf_k + rank)
    return sorted(scores, key=scores.__getitem__, reverse=True)


class HybridRetriever:
    """
    Dense + keyword search over the whole collection, fused by reciprocal rank.

    Purpose: retrieval for citizen questions (#137) and the beta search (#108); scored by
    `score-questions-command` (#136). Same `similarity_search` as Chroma's, minus filters.
    """

    def __init__(self, vectorstore: Chroma, keyword_index: KeywordIndex) -> None:
        self.vectorstore = vectorstore
        self.keyword_index = keyword_index

    def similarity_search(self, query: str, k: int) -> list[Document]:
        """
        The `k` best chunks of the fused dense and keyword rankings.

        NOTE: both rankings are at least `FETCH_K` deep, so the order doesn't depend on `k`:
        the harness scores at depth 100 and an answer reads the top 10 of the same ranking.
        """
        depth = max(k, FETCH_K)
        dense = self._dense_search(query, depth)
        keyword = self.keyword_index.search(query, depth)
        by_id = {c.id: c for c in dense + keyword}
        fused = fuse_rankings([[c.id for c in dense], [c.id for c in keyword]])
        return [by_id[cid].to_document() for cid in fused[:k]]

    def _dense_search(self, query: str, k: int) -> list[Chunk]:
        # the raw collection, since langchain-chroma 0.1 drops ids from its Documents
        got = self.vectorstore._collection.query(
            query_embeddings=[self.vectorstore.embeddings.embed_query(query)], n_results=k,
            include=["documents", "metadatas"])
        return [Chunk(i, t, m) for i, t, m in
                zip(got["ids"][0], got["documents"][0], got["metadatas"][0])]
