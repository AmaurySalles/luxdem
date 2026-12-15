"""
Read routes of the new front end (`frontend/`, `LUXDEM_API_URL`): the coalition-agreement
tracker, laws, citizen questions and search, plus the readers' feedback form.

NOTE: public and read-only, except `POST /api/feedback`. Shapes: `frontend/src/lib/api/types.ts`.
An unknown id or slug answers 404.
"""
from typing import Any

from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlmodel import Session

from ecodev_core import get_session

from app.methodo.site_api.feedback import record_feedback
from app.methodo.site_api.models import ChapterDetail
from app.methodo.site_api.models import ChapterSummary
from app.methodo.site_api.models import FeedbackAck
from app.methodo.site_api.models import FeedbackInput
from app.methodo.site_api.models import LawCard
from app.methodo.site_api.models import LawDetail
from app.methodo.site_api.models import QuestionDetail
from app.methodo.site_api.models import QuestionSummary
from app.methodo.site_api.models import SearchResult
from app.methodo.site_api.models import StatementDetail
from app.methodo.site_api.promises import chapter_detail
from app.methodo.site_api.promises import law_detail
from app.methodo.site_api.promises import list_chapters
from app.methodo.site_api.promises import list_laws
from app.methodo.site_api.promises import statement_detail
from app.methodo.site_api.questions import list_questions
from app.methodo.site_api.questions import question_detail
from app.methodo.site_api.search import search

router = APIRouter(prefix="/api", tags=["site"])
FEEDBACK_PATH = "/api/feedback"


def _found(item: Any, what: str) -> Any:
    if item is None:
        raise HTTPException(status_code=404, detail=f"{what} not found")
    return item


@router.get("/topics", response_model=list[ChapterSummary])
def get_topics(session: Session = Depends(get_session)) -> list[ChapterSummary]:
    return list_chapters(session)


@router.get("/topics/{slug}", response_model=ChapterDetail)
def get_topic(slug: str, session: Session = Depends(get_session)) -> ChapterDetail:
    return _found(chapter_detail(session, slug), "chapter")


@router.get("/statements/{statement_id}", response_model=StatementDetail)
def get_statement(statement_id: int,
                  session: Session = Depends(get_session)) -> StatementDetail:
    return _found(statement_detail(session, statement_id), "statement")


@router.get("/laws", response_model=list[LawCard])
def get_laws(session: Session = Depends(get_session)) -> list[LawCard]:
    return list_laws(session)


@router.get("/laws/{number}", response_model=LawDetail)
def get_law(number: str, session: Session = Depends(get_session)) -> LawDetail:
    return _found(law_detail(session, number), "law")


@router.get("/questions", response_model=list[QuestionSummary])
def get_questions(session: Session = Depends(get_session)) -> list[QuestionSummary]:
    return list_questions(session)


@router.get("/questions/{question_id}", response_model=QuestionDetail)
def get_question(question_id: str, session: Session = Depends(get_session)) -> QuestionDetail:
    return _found(question_detail(session, question_id), "question")


@router.get("/search", response_model=list[SearchResult])
def get_search(q: str = "", session: Session = Depends(get_session)) -> list[SearchResult]:
    return search(session, q)


@router.post("/feedback", response_model=FeedbackAck)
def post_feedback(feedback: FeedbackInput,
                  session: Session = Depends(get_session)) -> FeedbackAck:
    """Store a reader's report. A bad `kind` or a message over 4000 characters answers 400."""
    record_feedback(session, feedback)
    return FeedbackAck(ok=True)


async def feedback_validation_error(request: Request,
                                    error: RequestValidationError) -> JSONResponse:
    """
    400, not FastAPI's 422, for an invalid feedback body, as the front end expects.

    Purpose: installed on the app in `app.py`; other routes keep FastAPI's 422.
    """
    status = 400 if request.url.path == FEEDBACK_PATH else 422
    detail = [{key: value for key, value in item.items() if key not in ("input", "url")}
              for item in error.errors()]
    return JSONResponse(status_code=status, content={"detail": jsonable_encoder(detail)})
