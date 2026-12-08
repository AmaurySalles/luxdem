"""
Evidence retrieval for summaries and verdicts (#101): verbatim passages with stable ids.

- Search is grouped by document: one long law can't fill every slot (all 10 chunks of
  "mobilisation des terrains à bâtir" came from 8082, #100).
- Each passage has an id the verdict cites (`dossier/8589#42`, `onh/note-38.pdf#3`,
  `coalition#120`, `law/8535#12`, `avis/8535-10#3`); `find_citations` checks a verdict's
  citations against the passages it saw.
- A chunk's `anchor` metadata, when set, replaces its chunk index in the id: published laws
  have no pages, so they are cited by article (#112).
"""
import re
from enum import Enum
from pathlib import Path
from typing import Any

from langchain_chroma import Chroma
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


class Passage(BaseModel):
    id: str
    text: str


class DocEvidence(BaseModel):
    key: str
    metadata: dict[str, Any]
    passages: list[Passage]


def doc_key(metadata: dict[str, Any]) -> str:
    """
    Chunk's document key: `dossier/<number>`, `law/<number>`, `onh/<file>`, `coalition`, or
    `<doc_type>/<doc_ref>` for CHD documents (`avis/8535-10`).
    """
    doc_type = DocType(metadata["doc_type"])
    if doc_type in (DocType.DOSSIER, DocType.LAW):
        return f"{doc_type.value}/{metadata['number']}"
    if doc_type is DocType.ONH:
        # pre-fix chunks carry absolute file:// urls, post-fix ones `onh/<file>`
        return f"onh/{Path(metadata['source_url']).name}"
    if doc_type is DocType.COALITION:
        return doc_type.value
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
    docs: dict[str, DocEvidence] = {}
    for hit in hits:
        if _SKIPPED_HEADING in (hit.metadata.get("heading_path") or ""):
            continue
        key = doc_key(hit.metadata)
        if key not in docs:
            if len(docs) == n_docs:
                continue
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


def find_overcited_sentences(text: str, max_ids: int = MAX_IDS_PER_SENTENCE) -> list[str]:
    """Sentences of `text` citing more than `max_ids` passage ids."""
    return [sentence for sentence in _SENTENCE_END.split(text)
            if len(find_citations(sentence)) > max_ids]
