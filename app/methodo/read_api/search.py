"""
Search for the public read API: laws through the hybrid search (#139) over the whole corpus,
public promises and questions by their words, as the front end's mock does.
"""
import re
import unicodedata

from sqlmodel import select
from sqlmodel import Session

from app.db_model.tables.dossier import Dossier
from app.db_model.tables.dossier_summary import DossierSummary
from app.domain_model.read_api import SearchResult
from app.methodo.beta_search import Retriever
from app.methodo.beta_search import search_documents
from app.methodo.read_api.promises import PublicStatement
from app.methodo.read_api.promises import statement_title
from app.methodo.read_api.questions import PublicAnswer

MAX_RESULTS = 12  # as the front end's mock
LAW_HITS = 30  # passages fetched to find the laws
_SNIPPET = 220
_WORD = re.compile(r"[a-z0-9]{3,}")


def search(session: Session, retriever: Retriever, query: str,
           statements: list[PublicStatement], answers: list[PublicAnswer]) -> list[SearchResult]:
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
    numbers = list(dict.fromkeys(hit.metadata["number"] for hit in
                                 search_documents(retriever, query, None, k=LAW_HITS)
                                 if hit.metadata.get("number")))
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
