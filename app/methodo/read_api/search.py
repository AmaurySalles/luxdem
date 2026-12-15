"""
Search for the public read API: laws through the hybrid search (#139) over the whole corpus,
listed promises and public questions by their words, as the front end's mock does.
"""
import re
import unicodedata

import httpx
import ollama
from ecodev_core import logger_get

from sqlmodel import select
from sqlmodel import Session

from app.db_model.tables.dossier import Dossier
from app.db_model.tables.dossier_summary import DossierSummary
from app.domain_model.read_api import SearchResult
from app.methodo.beta_search import Retriever
from app.methodo.beta_search import search_documents
from app.methodo.read_api.promises import ListedStatement
from app.methodo.read_api.promises import statement_title
from app.methodo.read_api.questions import PublicAnswer

log = logger_get(__name__)

MAX_RESULTS = 12  # as the front end's mock
LAW_HITS = 30  # passages fetched to find the laws
_SNIPPET = 220
_WORD = re.compile(r"[a-z0-9]{3,}")


def search(session: Session, retriever: Retriever, query: str,
           statements: list[ListedStatement], answers: list[PublicAnswer]) -> list[SearchResult]:
    """Questions, then promises, then laws matching `query`; empty for an empty query."""
    words = _words(query)
    if not words:
        return []
    results = [SearchResult(kind="question", id=a.summary.id, title=a.summary.question,
                            snippet=a.summary.category, href=f"/questions/{a.summary.id}")
               for a in answers if words & _words(a.summary.question)]
    matched = sorted(((len(words & _words(s.statement.text)), s) for s in statements),
                     key=lambda pair: -pair[0])
    results += [SearchResult(kind="promesse", id=str(s.statement.id),
                             title=statement_title(s.statement),
                             snippet=s.statement.text[:_SNIPPET],
                             href=f"/promesses/{s.statement.id}")
                for score, s in matched if score]
    return (results + _laws(session, retriever, query))[:MAX_RESULTS]


def _laws(session: Session, retriever: Retriever, query: str) -> list[SearchResult]:
    """
    Laws whose passages the hybrid search finds; none when Ollama or the store is down, so
    the promises and questions matched by their words still come back.
    """
    try:
        hits = search_documents(retriever, query, None, k=LAW_HITS)
    except (ConnectionError, httpx.HTTPError, ollama.ResponseError) as error:
        log.warning(f"hybrid search unavailable, laws left out of the results: {error}")
        return []
    # CHD documents (avis, amendments, reports) carry the dossier in `doc_ref`: '8535-06'
    numbers = list(dict.fromkeys(
        number for hit in hits
        if (number := hit.metadata.get("number")
            or str(hit.metadata.get("doc_ref", "")).split("-")[0])))
    with_page = dict(session.exec(
        select(Dossier.number, Dossier.title).join(DossierSummary,
                                                   DossierSummary.dossier_id == Dossier.id)
        .where(Dossier.number.in_(numbers))).all())
    return [SearchResult(kind="loi", id=number, title=f"Projet de loi n° {number}",
                         snippet=with_page[number][:_SNIPPET], href=f"/lois/{number}")
            for number in numbers if number in with_page]


def _words(text: str) -> set[str]:
    folded = unicodedata.normalize("NFKD", text.lower())
    return set(_WORD.findall("".join(c for c in folded if not unicodedata.combining(c))))
