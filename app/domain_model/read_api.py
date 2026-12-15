"""
Response shapes of the public read API (`app/routers/read_api.py`), field for field the
contract of the Next.js front end (`frontend/src/lib/api/types.ts`, owned by Amaury).

NOTE: the front end owns the contract: change these only after `types.ts` changes, so that
`npm run gen:api` on /openapi.json gives back the same types.
"""
from typing import Literal

from pydantic import BaseModel
from pydantic import Field

from app.domain_model.verdict_per_law.law_assessment import TextStage
from app.domain_model.verdict_per_promise.statement import StatementAssessment

PassageKind = Literal["coalition", "dossier", "onh", "consolidated_law", "law"]
Engagement = Literal["fort", "moyen", "faible"]
Verifiability = Literal["forte", "moyenne", "faible"]
VoteLabel = Literal["Pour", "Contre", "Abstention"]
SearchKind = Literal["promesse", "loi", "question"]
FeedbackKindValue = Literal["erroné", "incomplet", "peu clair", "autre"]


class AssessmentCounts(BaseModel):
    """One count per `StatementAssessment` value, keyed by the French value."""
    tenu: int = 0
    partiellement_tenu: int = Field(0, alias="partiellement tenu")
    en_cours: int = Field(0, alias="en cours")
    sans_suite: int = Field(0, alias="sans suite")
    non_verifiable: int = Field(0, alias="non vérifiable")

    model_config = {"populate_by_name": True, "serialize_by_alias": True}


class Passage(BaseModel):
    id: str
    kind: PassageKind
    document_title: str
    official_url: str
    page: int | None
    quote: str


class Review(BaseModel):
    """Who checked a verdict: `auto` (the automatic source check) or an `expert` observatory."""
    level: Literal["auto", "expert"]
    organisation: str | None
    reviewed_at: str  # ISO date


class StatementSquare(BaseModel):
    id: int
    assessment: StatementAssessment | None  # None: « verdict à venir »
    title: str


class ChapterSummary(BaseModel):
    slug: str
    name: str
    minister: str | None
    analysed: bool
    counts: AssessmentCounts | None
    statements: list[StatementSquare]


class StatementCard(BaseModel):
    id: int
    title: str
    text: str
    assessment: StatementAssessment | None
    review: Review | None
    sub_topic: str
    law_count: int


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
    contribution: str


class ChapterRef(BaseModel):
    slug: str
    name: str


class StatementDetail(BaseModel):
    id: int
    chapter: ChapterRef
    sub_topic: str
    title: str
    text: str
    coalition_passage_id: str
    instrument: str
    engagement: Engagement
    verifiability: Verifiability
    assessment: StatementAssessment | None
    review: Review | None
    conclusion: str | None  # None with `assessment`; `analysis`, `gaps` and `laws` are then []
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


class Votes(BaseModel):
    for_: int = Field(alias="for")
    against: int
    abstain: int
    by_party: list[VoteRow]
    by_deputy: list[VoteRow]

    model_config = {"populate_by_name": True, "serialize_by_alias": True}


class OnhStance(BaseModel):
    follows: int
    contradicts: int
    ignores: int


class LinkedStatement(BaseModel):
    id: int
    title: str
    chapter: str
    sub_topic: str


class LawDetail(BaseModel):
    number: str
    title: str
    summary: str
    stage: TextStage
    steps: list[LawStep]
    author: str
    rapporteur: str | None
    commission: str
    onh: OnhStance | None
    statements: list[LinkedStatement]
    votes: Votes | None
    official_url: str


class QuestionSummary(BaseModel):
    id: str
    question: str
    category: str


class QuestionPart(BaseModel):
    heading: str
    answer: str | None


class QuestionDetail(QuestionSummary):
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
    target: str
    kind: FeedbackKindValue
    message: str = Field(max_length=4000)


class FeedbackAck(BaseModel):
    ok: Literal[True] = True
