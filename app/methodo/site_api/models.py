"""
Response shapes of the read API the Next.js front end calls (`frontend/src/lib/api/types.ts`).

NOTE: field names, nesting and enum values must match `types.ts` exactly: the front end reads
the JSON as is. Dates shown as text are French ("26 novembre 2025"), except
`Review.reviewed_at`, an ISO date the front end formats itself.
"""
from typing import Literal

from pydantic import BaseModel
from pydantic import Field

from app.domain_model import FeedbackKind
from app.domain_model import StatementAssessment
from app.domain_model import TextStage

PassageKind = Literal["coalition", "dossier", "onh", "consolidated_law", "law"]
ReviewLevel = Literal["auto", "expert"]
EngagementLabel = Literal["fort", "moyen", "faible"]
VerifiabilityLabel = Literal["forte", "moyenne", "faible"]
VoteLabel = Literal["Pour", "Contre", "Abstention"]
SearchKind = Literal["promesse", "loi", "question"]


class AssessmentCounts(BaseModel):
    """Shown verdicts per assessment, every value present: keys are `StatementAssessment` values."""
    tenu: int
    partiellement_tenu: int = Field(alias="partiellement tenu")
    en_cours: int = Field(alias="en cours")
    sans_suite: int = Field(alias="sans suite")
    non_verifiable: int = Field(alias="non vérifiable")

    @classmethod
    def of(cls, counts: dict[StatementAssessment, int]) -> "AssessmentCounts":
        return cls.model_validate({a.value: counts.get(a, 0) for a in StatementAssessment})


class Passage(BaseModel):
    """One cited passage, the same shape on every screen."""
    id: str
    kind: PassageKind
    document_title: str
    official_url: str
    page: int | None
    quote: str  # verbatim text of the passage


class Review(BaseModel):
    """
    Who checked a promise verdict.

    NOTE: `auto` until an observatory reviews it: then `expert`, with its `organisation`.
    """
    level: ReviewLevel
    organisation: str | None
    reviewed_at: str  # ISO date, e.g. '2026-12-12'


class StatementSquare(BaseModel):
    """One square of a tracker grid."""
    id: int
    assessment: StatementAssessment | None  # None: no verdict shown
    title: str


class ChapterSummary(BaseModel):
    """GET /api/topics: one entry per chapter of the coalition agreement."""
    slug: str
    name: str
    minister: str | None
    analysed: bool  # False while the chapter has no verdict shown
    counts: AssessmentCounts | None
    statements: list[StatementSquare]


class StatementCard(BaseModel):
    id: int
    title: str
    text: str
    assessment: StatementAssessment | None
    sub_topic: str
    law_count: int
    review: Review | None


class LawCard(BaseModel):
    number: str
    title: str
    stage: TextStage
    stage_date: str | None


class SubTopic(BaseModel):
    slug: str
    name: str
    counts: AssessmentCounts
    statements: list[StatementSquare]


class ChapterDetail(BaseModel):
    """GET /api/topics/{slug}"""
    slug: str
    name: str
    minister: str | None
    updated_at: str
    counts: AssessmentCounts
    sub_topics: list[SubTopic]
    statements: list[StatementCard]
    laws: list[LawCard]
    law_total: int


class LawContribution(LawCard):
    contribution: str  # what the law does for the promise, with its citations


class ChapterRef(BaseModel):
    slug: str
    name: str


class StatementDetail(BaseModel):
    """GET /api/statements/{id}"""
    id: int
    chapter: ChapterRef
    sub_topic: str
    title: str
    text: str
    coalition_passage_id: str
    instrument: str
    engagement: EngagementLabel
    verifiability: VerifiabilityLabel
    assessment: StatementAssessment | None
    review: Review | None
    conclusion: str | None
    analysis: list[str]
    gaps: list[str]
    laws: list[LawContribution]
    passages: list[Passage]
    model: str
    documents_consulted: int


class LawStep(BaseModel):
    stage: TextStage
    done: bool
    date: str | None
    detail: str


class VoteRow(BaseModel):
    name: str
    vote: VoteLabel
    detail: str


class OnhStances(BaseModel):
    follows: int
    contradicts: int
    ignores: int


class LawStatement(BaseModel):
    id: int
    title: str
    chapter: str
    sub_topic: str


class Votes(BaseModel):
    for_: int = Field(alias="for", serialization_alias="for")
    against: int
    abstain: int
    by_party: list[VoteRow]
    by_deputy: list[VoteRow]

    model_config = {"populate_by_name": True}


class LawDetail(BaseModel):
    """GET /api/laws/{number}"""
    number: str
    title: str
    summary: str
    stage: TextStage
    steps: list[LawStep]
    author: str
    rapporteur: str | None
    commission: str
    onh: OnhStances | None
    statements: list[LawStatement]
    votes: Votes | None
    official_url: str


class QuestionSummary(BaseModel):
    id: str
    question: str
    category: str


class QuestionPart(BaseModel):
    heading: str
    answer: str | None  # None when the documents consulted hold no answer


class QuestionDetail(QuestionSummary):
    """GET /api/questions/{id}"""
    parts: list[QuestionPart]
    passages: list[Passage]
    published_at: str


class SearchResult(BaseModel):
    kind: SearchKind
    id: str
    title: str
    snippet: str
    href: str


class FeedbackInput(BaseModel):
    """POST /api/feedback"""
    target: str = Field(min_length=1, max_length=200)  # page it is about: 'promesse/101'
    kind: FeedbackKind
    message: str = Field(min_length=1, max_length=4000)


class FeedbackAck(BaseModel):
    ok: bool
