"""
The public read API of the Next.js front end (frontend/src/lib/api/types.ts, Amaury's
checklist of 2026-12-15): 8 read routes and the feedback route. Shapes: `domain_model.read_api`.

NOTE: only verdicts and answers that pass the automatic source check are served. No login and
open CORS: the demo runs on one laptop and must not be exposed until #152 adds both.
"""
from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from sqlmodel import Session

from ecodev_core import get_session

from app.constants import BETA_BUNDLE_DIR
from app.constants import COALITION_URL
from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import persist_verdict_feedback  # noqa: E501
from app.db_model.tables.verdict_per_law.verdict_review import VerdictFeedback
from app.domain_model import FeedbackKind
from app.domain_model.read_api import ChapterDetail
from app.domain_model.read_api import ChapterSummary
from app.domain_model.read_api import FeedbackAck
from app.domain_model.read_api import FeedbackInput
from app.domain_model.read_api import LawCard
from app.domain_model.read_api import LawDetail
from app.domain_model.read_api import QuestionDetail
from app.domain_model.read_api import QuestionSummary
from app.domain_model.read_api import SearchResult
from app.domain_model.read_api import StatementDetail
from app.methodo.beta_search import site_retriever
from app.methodo.read_api.chapters import chapter_detail
from app.methodo.read_api.chapters import chapter_summaries
from app.methodo.read_api.chapters import statement_detail
from app.methodo.read_api.laws import law_detail
from app.methodo.read_api.laws import law_list
from app.methodo.read_api.passages import read_api_passages
from app.methodo.read_api.promises import public_statements
from app.methodo.read_api.questions import public_answers
from app.methodo.read_api.search import search

router = APIRouter(prefix="/api", tags=["read"])
FEEDBACK_TESTER = "site public"  # the front end has no login yet


@router.get("/topics", response_model=list[ChapterSummary])
def list_topics(session: Session = Depends(get_session)) -> list[ChapterSummary]:
    return chapter_summaries(public_statements(session))


@router.get("/topics/{slug}", response_model=ChapterDetail)
def get_topic(slug: str, session: Session = Depends(get_session)) -> ChapterDetail:
    return _found(chapter_detail(session, slug, public_statements(session)), "chapter", slug)


@router.get("/statements/{statement_id}", response_model=StatementDetail)
def get_statement(statement_id: int, session: Session = Depends(get_session)) -> StatementDetail:
    detail = statement_detail(session, site_retriever(BETA_BUNDLE_DIR).vectorstore,
                              statement_id, public_statements(session), COALITION_URL)
    return _found(detail, "statement", str(statement_id))


@router.get("/laws", response_model=list[LawCard])
def list_laws(session: Session = Depends(get_session)) -> list[LawCard]:
    return law_list(session, public_statements(session))


@router.get("/laws/{number}", response_model=LawDetail)
def get_law(number: str, session: Session = Depends(get_session)) -> LawDetail:
    return _found(law_detail(session, number, public_statements(session)), "law", number)


@router.get("/questions", response_model=list[QuestionSummary])
def list_questions(session: Session = Depends(get_session)) -> list[QuestionSummary]:
    return [answer.summary for answer in public_answers(session)]


@router.get("/questions/{question_id}", response_model=QuestionDetail)
def get_question(question_id: str, session: Session = Depends(get_session)) -> QuestionDetail:
    answer = _found(next((a for a in public_answers(session) if a.summary.id == question_id),
                         None), "question", question_id)
    passages = read_api_passages(session, site_retriever(BETA_BUNDLE_DIR).vectorstore,
                                 answer.cited, COALITION_URL)
    return QuestionDetail(**answer.summary.model_dump(), parts=answer.parts,
                          passages=passages, published_at=answer.published_at)


@router.get("/search", response_model=list[SearchResult])
def search_all(q: str = "", session: Session = Depends(get_session)) -> list[SearchResult]:
    if not q.strip():
        return []
    return search(session, site_retriever(BETA_BUNDLE_DIR), q, public_statements(session),
                  public_answers(session))


@router.post("/feedback", response_model=FeedbackAck)
def send_feedback(feedback: FeedbackInput, session: Session = Depends(get_session)) -> FeedbackAck:
    """
    Store a reader's report. Its target page ('promesse/101') goes in `dossier_number` until
    the feedback table gets a target column (after the demo).
    """
    persist_verdict_feedback(session, VerdictFeedback(
        dossier_number=feedback.target, tester=FEEDBACK_TESTER,
        kind=FeedbackKind(feedback.kind), text=feedback.message.strip()))
    return FeedbackAck()


def _found[T](value: T | None, what: str, key: str) -> T:
    if value is None:
        raise HTTPException(status_code=404, detail=f"unknown {what}: {key}")
    return value
