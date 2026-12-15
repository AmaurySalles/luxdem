"""
Published answers to citizen questions (#137, #138), as the front end shows them.

NOTE: the `question_answer` table has no publish flag. A stored answer is published once its
question is in `PUBLISHED_QUESTIONS`, which gives it a stable URL id and a category.
"""
from dataclasses import dataclass

from sqlmodel import select
from sqlmodel import Session

from app.db_model.tables.question_answer import QuestionAnswer
from app.methodo.question_answer import CitedAnswer
from app.methodo.site_api.common import cited_ids
from app.methodo.site_api.common import fold
from app.methodo.site_api.common import french_date
from app.methodo.site_api.common import to_site_passages
from app.methodo.site_api.models import QuestionDetail
from app.methodo.site_api.models import QuestionPart
from app.methodo.site_api.models import QuestionSummary


@dataclass(frozen=True)
class PublishedQuestion:
    id: str  # URL id: /questions/<id>
    category: str
    starts_with: str  # start of the stored question text, compared without accents or case


PUBLISHED_QUESTIONS = (
    # eval/questions/etat_des_lieux.yaml; the home page links /questions/etat-des-lieux
    PublishedQuestion("etat-des-lieux", "Bail d’habitation",
                      "Que se passe-t-il si aucun état des lieux d'entrée"),
)


def published_answers(session: Session) -> list[tuple[PublishedQuestion, QuestionAnswer]]:
    """Each published question with its stored answer, in `PUBLISHED_QUESTIONS` order."""
    answers = list(session.exec(select(QuestionAnswer)).all())
    found = []
    for published in PUBLISHED_QUESTIONS:
        prefix = fold(published.starts_with)
        answer = next((a for a in answers if fold(a.question).startswith(prefix)), None)
        if answer is not None:
            found.append((published, answer))
    return found


def list_questions(session: Session) -> list[QuestionSummary]:
    """GET /api/questions"""
    return [QuestionSummary(id=published.id, question=answer.question,
                            category=published.category)
            for published, answer in published_answers(session)]


def question_detail(session: Session, question_id: str) -> QuestionDetail | None:
    """GET /api/questions/{id}; None for an unknown or unpublished id."""
    found = next((pair for pair in published_answers(session) if pair[0].id == question_id),
                 None)
    if found is None:
        return None
    published, stored = found
    answer = CitedAnswer.model_validate_json(stored.result_json)
    parts = [QuestionPart(heading=part.sub_question.question,
                          answer=None if part.abstains else part.answer)
             for part in answer.parts]
    seen = {p.id: p for p in answer.passages}
    cited = [seen[pid] for pid in cited_ids([p.answer for p in parts if p.answer])
             if pid in seen]
    return QuestionDetail(id=published.id, question=stored.question,
                          category=published.category, parts=parts,
                          passages=to_site_passages(session, cited),
                          published_at=french_date(stored.generated_at.date()))
