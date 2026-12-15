"""
Coalition-agreement tracker of the front end: chapters, their promises and the verdict on each
promise (output of `methodo/verdict_per_promise/`).

NOTE: a promise is a Statement engaged enough to be judged (`ENGAGEMENT_THRESHOLD`). Its verdict
is shown only when it passes the automatic source check (`passes_source_check`). A promise
without a shown verdict is still listed, with `assessment: null` and `review: null`.
"""
import json
from collections import Counter
from dataclasses import dataclass

from sqlmodel import Session

from app.db_model.retrievers.dossier_retriever import retrieve_dossiers_by_numbers
from app.db_model.retrievers.verdict_per_promise.statement_retriever import retrieve_coalition_statements  # noqa: E501
from app.db_model.retrievers.verdict_per_promise.statement_retriever import retrieve_coalition_topics  # noqa: E501
from app.db_model.retrievers.verdict_per_promise.statement_retriever import retrieve_statement_verdicts  # noqa: E501
from app.db_model.tables.verdict_per_promise.coalition_statement import CoalitionStatement
from app.db_model.tables.verdict_per_promise.coalition_statement import CoalitionTopic
from app.db_model.tables.verdict_per_promise.statement_verdict import StatementVerdict
from app.domain_model import Instrument
from app.domain_model import StatementAssessment
from app.methodo.evidence import Passage as EvidencePassage
from app.methodo.site_api.common import CHAPTER_MINISTERS
from app.methodo.site_api.common import CHAPTER_ORDER
from app.methodo.site_api.common import chapter_by_slug
from app.methodo.site_api.common import cited_ids
from app.methodo.site_api.common import french_date
from app.methodo.site_api.common import slugify
from app.methodo.site_api.common import to_site_passages
from app.methodo.site_api.laws import build_law_detail
from app.methodo.site_api.laws import law_card
from app.methodo.site_api.laws import law_cards
from app.methodo.site_api.models import AssessmentCounts
from app.methodo.site_api.models import ChapterDetail
from app.methodo.site_api.models import ChapterRef
from app.methodo.site_api.models import ChapterSummary
from app.methodo.site_api.models import EngagementLabel
from app.methodo.site_api.models import LawCard
from app.methodo.site_api.models import LawContribution
from app.methodo.site_api.models import LawDetail
from app.methodo.site_api.models import LawStatement
from app.methodo.site_api.models import Review
from app.methodo.site_api.models import StatementCard
from app.methodo.site_api.models import StatementDetail
from app.methodo.site_api.models import StatementSquare
from app.methodo.site_api.models import SubTopic
from app.methodo.site_api.models import VerifiabilityLabel
from app.methodo.verdict_per_promise.analyzer import StatementVerdictResult
from app.methodo.verdict_per_promise.pipeline import ENGAGEMENT_THRESHOLD
from app.methodo.verdict_per_promise.pipeline import normalised_engagement

TITLE_LENGTH = 90  # characters of a promise's text shown as its title
_ASSESSMENT_ORDER = list(StatementAssessment)


@dataclass(frozen=True)
class Promise:
    """One promise with its Topic and, when it passes the source check, its verdict."""
    statement: CoalitionStatement
    topic: CoalitionTopic
    verdict: StatementVerdict | None  # None: not judged yet
    result: StatementVerdictResult | None  # None: not judged, or unreadable
    shown: bool

    @property
    def assessment(self) -> StatementAssessment | None:
        return self.verdict.assessment if self.shown else None

    @property
    def chapter(self) -> str:
        return self.topic.chapter

    @property
    def sub_topic(self) -> str:
        """
        The agreement's sub-section the promise comes from, e.g. 'Location-vente'.

        NOTE: the Topic's heading path is 'Chapter > Sub-section'; a chapter's text before its
        first sub-header is a Topic named after the chapter.
        """
        return self.topic.heading_path.split(" > ")[-1]

    @property
    def title(self) -> str:
        return statement_title(self.statement.text)

    @property
    def review(self) -> Review | None:
        if not self.shown:
            return None
        return Review(level="auto", organisation=None,
                      reviewed_at=self.verdict.generated_at.date().isoformat())


def passes_source_check(statement: CoalitionStatement,
                        verdict: StatementVerdict | None,
                        result: StatementVerdictResult | None,
                        ) -> bool:
    """
    True when the verdict on `statement` may be shown on the site.

    Purpose: only promise verdicts that pass an automatic source check are shown (demo of
    2026-12-18). Until an observatory reviews them, this check is the only gate.

    NOTE: the check holds when the model gave a usable assessment, the Statement's quote was
    found verbatim in the agreement, and every passage the verdict cites is one it was shown.
    """
    return (verdict is not None and result is not None
            and verdict.assessment is not None
            and statement.quote_verified
            and not result.unknown_citations)


def statement_title(text: str) -> str:
    """
    Short title of a promise: its first sentence, cut at a word under `TITLE_LENGTH`.

    NOTE: Statements have no title of their own yet.
    """
    first = text.strip().split(". ")[0].rstrip(".")
    if len(first) <= TITLE_LENGTH:
        return first
    return first[:TITLE_LENGTH].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def load_promises(session: Session, chapters: list[str] | None = None) -> list[Promise]:
    """
    Promises of the given chapters (default: every chapter), in the agreement's reading order.

    Purpose: one read of Topics, Statements and verdicts for every tracker route.
    """
    topics = {topic.id: topic for topic in retrieve_coalition_topics(session, chapters)}
    engagement = normalised_engagement(retrieve_coalition_statements(session))
    statements = [s for s in retrieve_coalition_statements(session, list(topics))
                  if engagement[s.id] >= ENGAGEMENT_THRESHOLD]
    verdicts = retrieve_statement_verdicts(session, [s.id for s in statements])
    promises = []
    for statement in statements:
        verdict = verdicts.get(statement.id)
        result = _load_result(verdict)
        promises.append(Promise(statement, topics[statement.topic_id], verdict, result,
                                passes_source_check(statement, verdict, result)))
    return promises


def list_chapters(session: Session) -> list[ChapterSummary]:
    """GET /api/topics: every chapter, with its squares once one of its verdicts is shown."""
    by_chapter = _by_chapter(load_promises(session))
    summaries = []
    for name in CHAPTER_ORDER:
        promises = by_chapter.get(name, [])
        analysed = any(p.shown for p in promises)
        summaries.append(ChapterSummary(
            slug=slugify(name), name=name, minister=CHAPTER_MINISTERS.get(name),
            analysed=analysed, counts=counts(promises) if analysed else None,
            statements=squares(promises) if analysed else []))
    return summaries


def chapter_detail(session: Session, slug: str) -> ChapterDetail | None:
    """GET /api/topics/{slug}; None for an unknown slug."""
    name = chapter_by_slug(slug)
    if name is None:
        return None
    promises = load_promises(session, [name])
    sub_topics: dict[str, list[Promise]] = {}
    for promise in promises:
        sub_topics.setdefault(promise.sub_topic, []).append(promise)
    laws = law_cards(session, linked_dossier_numbers(promises))
    judged = [p.verdict.generated_at for p in promises if p.shown]
    return ChapterDetail(
        slug=slug, name=name, minister=CHAPTER_MINISTERS.get(name),
        updated_at=french_date(max(judged).date()) if judged else "",
        counts=counts(promises),
        sub_topics=[SubTopic(slug=slugify(sub), name=sub, counts=counts(items),
                             statements=squares(items))
                    for sub, items in sub_topics.items()],
        statements=[statement_card(p) for p in promises],
        laws=laws, law_total=len(laws))


def statement_detail(session: Session, statement_id: int) -> StatementDetail | None:
    """GET /api/statements/{id}; None when the id is no promise."""
    promise = next((p for p in load_promises(session) if p.statement.id == statement_id), None)
    if promise is None:
        return None
    statement, result = promise.statement, promise.result if promise.shown else None
    coalition = EvidencePassage(id=statement.passage_id, text=statement.quote)
    contributions = result.dossiers if result else []
    cards = {card.number: card for card in law_cards(session, [d.number for d in contributions])}
    laws = [LawContribution(**(cards.get(d.number) or law_card(d.number, d.title, d.text_stage))
                            .model_dump(), contribution=d.contribution)
            for d in contributions]
    texts = ([result.conclusion, result.analysis_text, *result.gaps_identified,
              *(d.contribution for d in contributions)] if result else [])
    seen = {p.id: p for p in result.passages} if result else {}
    cited = [seen[pid] for pid in cited_ids(texts) if pid in seen and pid != coalition.id]
    return StatementDetail(
        id=statement.id,
        chapter=ChapterRef(slug=slugify(promise.chapter), name=promise.chapter),
        sub_topic=promise.sub_topic, title=promise.title, text=statement.text,
        coalition_passage_id=statement.passage_id,
        instrument=_instrument(statement),
        engagement=engagement_label(statement.engagement),
        verifiability=verifiability_label(statement.verifiability),
        assessment=promise.assessment, review=promise.review,
        conclusion=result.conclusion if result else None,
        analysis=_paragraphs(result.analysis_text) if result else [],
        gaps=list(result.gaps_identified) if result else [],
        laws=laws,
        passages=to_site_passages(session, [coalition, *cited],
                                  quotes={coalition.id: statement.quote}),
        model=_model_name(promise.verdict.model_used) if result else "",
        documents_consulted=_documents_consulted(result) if result else 0)


def list_laws(session: Session) -> list[LawCard]:
    """
    GET /api/laws: the dossiers the shown promise verdicts rest on, furthest stage first.

    NOTE: a law is listed through the promises it serves, so every law page links back to the
    tracker.
    """
    return law_cards(session, linked_dossier_numbers(load_promises(session)))


def law_detail(session: Session, number: str) -> LawDetail | None:
    """GET /api/laws/{number}; None for a dossier not in the DB."""
    dossier = next(iter(retrieve_dossiers_by_numbers(session, [number])), None)
    if dossier is None:
        return None
    statements = [LawStatement(id=p.statement.id, title=p.title, chapter=p.chapter,
                               sub_topic=p.sub_topic)
                  for p in load_promises(session)
                  if p.shown and any(d.number == number for d in p.result.dossiers)]
    return build_law_detail(session, dossier, statements)


def statement_card(promise: Promise) -> StatementCard:
    return StatementCard(
        id=promise.statement.id, title=promise.title, text=promise.statement.text,
        assessment=promise.assessment, sub_topic=promise.sub_topic,
        law_count=len(promise.result.dossiers) if promise.shown else 0,
        review=promise.review)


def linked_dossier_numbers(promises: list[Promise]) -> list[str]:
    """Numbers of the dossiers the shown verdicts rest on, each once."""
    return list(dict.fromkeys(d.number for p in promises if p.shown for d in p.result.dossiers))


def counts(promises: list[Promise]) -> AssessmentCounts:
    """Shown verdicts per assessment, every assessment present."""
    return AssessmentCounts.of(Counter(p.assessment for p in promises if p.assessment))


def squares(promises: list[Promise]) -> list[StatementSquare]:
    """Squares sorted by assessment, those without a shown verdict last: a stacked bar."""
    def rank(promise: Promise) -> int:
        return (_ASSESSMENT_ORDER.index(promise.assessment) if promise.assessment
                else len(_ASSESSMENT_ORDER))
    return [StatementSquare(id=p.statement.id, assessment=p.assessment, title=p.title)
            for p in sorted(promises, key=rank)]


def engagement_label(score: float) -> EngagementLabel:
    """The model's raw engagement score (0 to 1) in words."""
    return "fort" if score >= 0.7 else "moyen" if score >= 0.4 else "faible"


def verifiability_label(score: float) -> VerifiabilityLabel:
    """The model's raw verifiability score (0 to 1) in words."""
    return "forte" if score >= 0.7 else "moyenne" if score >= 0.4 else "faible"


def _by_chapter(promises: list[Promise]) -> dict[str, list[Promise]]:
    grouped: dict[str, list[Promise]] = {}
    for promise in promises:
        grouped.setdefault(promise.chapter, []).append(promise)
    return grouped


def _load_result(verdict: StatementVerdict | None) -> StatementVerdictResult | None:
    if verdict is None:
        return None
    try:
        return StatementVerdictResult.model_validate(json.loads(verdict.result_json))
    except ValueError:  # a malformed stored result fails the source check
        return None


def _instrument(statement: CoalitionStatement) -> str:
    if statement.instrument is Instrument.Other and statement.instrument_detail:
        return statement.instrument_detail
    return statement.instrument.value if statement.instrument else "non précisé"


def _paragraphs(text: str) -> list[str]:
    return [part.strip() for part in text.split("\n") if part.strip()]


def _model_name(model_used: str) -> str:
    """'mistral-small3.2:24b@5a408ab55df5/statement-prompt-2' -> 'mistral-small3.2:24b'."""
    return f"{model_used.split('@')[0].split('/')[0]} (version figée)"


def _documents_consulted(result: StatementVerdictResult) -> int:
    """Documents the verdict saw: those of its passages and the candidate dossiers."""
    keys = {p.id.split("#")[0] for p in result.passages}
    numbers = {key.split("/", 1)[1].split("-")[0] for key in keys if "/" in key}
    return len(keys) + len(set(result.candidates_considered) - numbers)
