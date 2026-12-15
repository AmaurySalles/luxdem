"""
Search of the front end: promises, laws and questions that match a query, each linking its page.

NOTE: two sources, merged. Words of the query are matched against the promises, laws and
questions the site shows. The hybrid search over every document consulted (#139) then adds
the laws and promises whose passages match, so 'garantie locative' finds a law whose title
doesn't say it.
"""
from ecodev_core import logger_get
from sqlmodel import Session

from app.db_model.retrievers.dossier_retriever import retrieve_dossiers_by_numbers
from app.methodo.evidence import DocType
from app.methodo.site_api.common import fold
from app.methodo.site_api.models import SearchResult
from app.methodo.site_api.promises import linked_dossier_numbers
from app.methodo.site_api.promises import load_promises
from app.methodo.site_api.questions import published_answers

log = logger_get(__name__)

MAX_RESULTS = 12
SNIPPET_LENGTH = 220
MIN_WORD = 3  # shorter words ('de', 'la') match everything
_LAW_DOC_TYPES = {DocType.DOSSIER, DocType.LAW, DocType.AVIS, DocType.AMENDMENT,
                  DocType.GOVERNMENT_POSITION, DocType.COMMITTEE_REPORT}


def search(session: Session, query: str) -> list[SearchResult]:
    """
    GET /api/search?q=: the best `MAX_RESULTS` results, [] for an empty query.

    Purpose: the search page and the header search box.
    """
    words = [w for w in fold(query).split() if len(w) >= MIN_WORD]
    if not words:
        return []
    promises = [p for p in load_promises(session) if p.shown]
    law_numbers = linked_dossier_numbers(promises)
    laws = {d.number: d for d in retrieve_dossiers_by_numbers(session, law_numbers)}

    def score(text: str) -> int:
        folded = fold(text)
        return sum(word in folded for word in words)

    scored: dict[tuple[str, str], tuple[float, SearchResult]] = {}

    def add(points: float, result: SearchResult) -> None:
        key = (result.kind, result.id)
        if points > 0 and points > scored.get(key, (0, None))[0]:
            scored[key] = (points, result)

    for published, answer in published_answers(session):
        add(score(f"{answer.question} {published.category}"), SearchResult(
            kind="question", id=published.id, title=answer.question,
            snippet=published.category, href=f"/questions/{published.id}"))
    for promise in promises:
        add(score(promise.statement.text), _promise_result(promise))
    for number, dossier in laws.items():
        add(score(f"{number} {dossier.title}"), _law_result(number, dossier.title))
    for rank, (kind, ref, text) in enumerate(_passage_hits(query)):
        points = len(words) / (rank + 2)  # under a full keyword match, decaying with rank
        if kind == "loi" and ref in laws:
            add(points, _law_result(ref, laws[ref].title, text))
        elif kind == "coalition":
            for promise in promises:
                if promise.statement.passage_id == ref:
                    add(points, _promise_result(promise))
    ranked = sorted(scored.values(), key=lambda pair: -pair[0])
    return [result for _, result in ranked[:MAX_RESULTS]]


def _promise_result(promise) -> SearchResult:
    return SearchResult(kind="promesse", id=str(promise.statement.id), title=promise.title,
                        snippet=_snippet(promise.statement.text),
                        href=f"/promesses/{promise.statement.id}")


def _law_result(number: str, title: str, passage: str | None = None) -> SearchResult:
    return SearchResult(kind="loi", id=number, title=f"Projet de loi n° {number}",
                        snippet=_snippet(passage or title), href=f"/lois/{number}")


def _snippet(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= SNIPPET_LENGTH else text[:SNIPPET_LENGTH].rsplit(" ", 1)[0] + "…"


def _passage_hits(query: str) -> list[tuple[str, str, str]]:
    """
    (kind, ref, passage text) of the hybrid search's hits, best first: ('loi', dossier number)
    or ('coalition', passage id).

    NOTE: empty when the search can't run (no vector store, embedder down): the keyword match
    still answers.
    """
    from app.constants import BETA_BUNDLE_DIR
    from app.methodo.beta_search import search_documents
    from app.methodo.beta_search import site_retriever
    try:
        hits = search_documents(site_retriever(BETA_BUNDLE_DIR), query,
                                _LAW_DOC_TYPES | {DocType.COALITION})
    except Exception as error:
        log.warning(f"Hybrid search unavailable, keyword match only: {error}")
        return []
    found = []
    for hit in hits:
        if hit.doc_type is DocType.COALITION:
            found.append(("coalition", hit.passage.id, hit.passage.text))
            continue
        number = hit.metadata.get("number") or str(hit.metadata.get("doc_ref", "")).split("-")[0]
        if number:
            found.append(("loi", str(number), hit.passage.text))
    return found
