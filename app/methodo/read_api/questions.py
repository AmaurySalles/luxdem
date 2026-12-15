"""
Citizen questions for the public read API: the curated questions (eval/questions/*.yaml) whose
stored answer passes the automatic check and cites at least one of its expected sources. The
demo has one: « état des lieux ».
"""
from dataclasses import dataclass

from sqlmodel import Session

from app.db_model.retrievers.question_answer_retriever import retrieve_question_answer
from app.domain_model.read_api import QuestionPart
from app.domain_model.read_api import QuestionSummary
from app.methodo.evidence import find_citations
from app.methodo.evidence import Passage
from app.methodo.question_answer import CitedAnswer
from app.methodo.question_eval import load_questions
from app.methodo.question_eval import score_answer
from app.methodo.read_api.auto_check import answer_check

QUESTION_CATEGORY = "Logement"  # the one category of the demo's questions


def question_slug(qid: str) -> str:
    """The id the front end links: 'etat_des_lieux' -> 'etat-des-lieux'."""
    return qid.replace("_", "-")


@dataclass(frozen=True)
class PublicAnswer:
    summary: QuestionSummary
    parts: list[QuestionPart]
    cited: list[Passage]  # the passages the answer cites, in order of first citation
    published_at: str


def public_answers(session: Session) -> list[PublicAnswer]:
    """Curated questions with a stored answer that passes the check, in file order."""
    public = []
    for question in load_questions():
        stored = retrieve_question_answer(session, question.text)
        if stored is None:
            continue
        answer = CitedAnswer.model_validate_json(stored.result_json)
        # a curated question has ground truth: an answer citing none of it is off the point,
        # however well its words match its passages (« état des lieux », Darius 2026-12-15)
        if answer_check(answer) or not score_answer(answer, question).cited_sources:
            continue
        parts = [QuestionPart(heading=part.sub_question.question,
                              answer=None if part.abstains else part.answer)
                 for part in answer.parts]
        by_id = {p.id: p for p in answer.passages}
        order = dict.fromkeys(pid for part in parts if part.answer
                              for pid in find_citations(part.answer))
        public.append(PublicAnswer(
            QuestionSummary(id=question_slug(question.qid), question=question.text,
                            category=QUESTION_CATEGORY),
            parts, [by_id[pid] for pid in order if pid in by_id],
            stored.generated_at.isoformat()))
    return public
