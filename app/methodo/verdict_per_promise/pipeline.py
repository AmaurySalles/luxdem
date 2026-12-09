"""
Per-promise verdicts: for each Statement of the coalition agreement, which laws filed since
the Government took office deliver it. Two steps, each cached per model and prompt version:

1. `statement_extraction_pipeline`: cut each Topic (sub-section) into scored Statements.
2. `statement_verdict_pipeline`: judge every Statement engaged enough against the dossiers
   closest to it.

A Topic has no verdict of its own: `topic_verdict_distributions` counts its Statements'.
"""
from collections import Counter
from dataclasses import dataclass

from ecodev_core import logger_get
from sqlmodel import Session

from app.db_model.retrievers.dossier_retriever import retrieve_dossiers_filed_since
from app.db_model.retrievers.verdict_per_promise.statement_retriever import persist_statement_verdict
from app.db_model.retrievers.verdict_per_promise.statement_retriever import replace_topic_statements
from app.db_model.retrievers.verdict_per_promise.statement_retriever import retrieve_coalition_statements
from app.db_model.retrievers.verdict_per_promise.statement_retriever import retrieve_coalition_topics
from app.db_model.retrievers.verdict_per_promise.statement_retriever import retrieve_statement_verdicts
from app.db_model.retrievers.verdict_per_promise.statement_retriever import upsert_coalition_topic
from app.db_model.tables.verdict_per_promise.coalition_statement import CoalitionStatement
from app.domain_model import StatementAssessment
from app.methodo.chroma import get_create_chroma_vectorstore
from app.methodo.local_llm import CHAT_MODEL_ID
from app.methodo.local_llm import get_local_llm_client
from app.methodo.main_pipeline import OLLAMA_EMBEDDING_MODEL
from app.methodo.summarizer import get_or_generate_law_summary
from app.methodo.text_stage import text_stage
from app.methodo.verdict_per_promise.analyzer import generate_statement_verdict
from app.methodo.verdict_per_promise.analyzer import STATEMENT_VERDICT_PROMPT_VERSION
from app.methodo.verdict_per_promise.analyzer import StatementUnderReview
from app.methodo.verdict_per_promise.candidates import counts_towards_statements
from app.methodo.verdict_per_promise.candidates import ELIGIBLE_TYPES
from app.methodo.verdict_per_promise.candidates import GOVERNMENT_START
from app.methodo.verdict_per_promise.candidates import retrieve_candidates
from app.methodo.verdict_per_promise.extractor import extract_statements
from app.methodo.verdict_per_promise.extractor import STATEMENT_PROMPT_VERSION
from app.methodo.verdict_per_promise.topics import load_topic_sources

log = logger_get(__name__)

# A Statement is judged when its normalised engagement reaches this. A starting value, to be
# revised from the score distribution of a first run (scripts/coalition_chunks_review.ipynb).
ENGAGEMENT_THRESHOLD = 0.5
# Stored as model_used: a new model or a new prompt regenerates the Statements / the verdicts
STATEMENT_VERSION = f"{CHAT_MODEL_ID}/statement-prompt-{STATEMENT_PROMPT_VERSION}"
STATEMENT_VERDICT_VERSION = (f"{CHAT_MODEL_ID}/statement-verdict-prompt-"
                             f"{STATEMENT_VERDICT_PROMPT_VERSION}")


@dataclass(frozen=True)
class TopicVerdictDistribution:
    """What a Topic shows in place of a verdict: how its Statements were judged."""
    chapter: str
    heading_path: str
    assessments: dict[StatementAssessment, int]
    without_assessment: int  # judged, but the model's answer fitted no rule
    awaiting_verdict: int  # engaged enough, not judged yet
    below_threshold: int  # not engaged enough to be judged


def statement_extraction_pipeline(session: Session, chapters: list[str] | None = None) -> None:
    """
    Statements for each Topic of the given chapters lacking them from the pinned chat model.

    Purpose: first step of the per-promise verdict (`extract-statements-command`).

    NOTE: re-extracting a Topic deletes the verdicts on its former Statements. A Topic the
    model returns nothing usable for keeps what it had and is retried on the next run.

    Args:
        session: Active database session.
        chapters: chapter titles of the agreement, as in the chunks' `header`; None for all.
    """
    client = get_local_llm_client()
    vectorstore = get_create_chroma_vectorstore(model=OLLAMA_EMBEDDING_MODEL)
    sources = load_topic_sources(vectorstore, chapters)
    if not sources:
        log.warning(f"No coalition chunks for chapters {chapters}: check the chapter titles")
    for source in sources:
        topic = upsert_coalition_topic(session, source.chapter, source.heading_path,
                                       source.position)
        stored = retrieve_coalition_statements(session, [topic.id])
        if stored and all(s.model_used == STATEMENT_VERSION for s in stored):
            log.info(f"Using cached statements for '{source.heading_path}'")
            continue
        log.info(f"Extracting statements of '{source.heading_path}'")
        extracted = extract_statements(client, source)
        if not extracted:
            continue
        replace_topic_statements(session, topic.id, [
            CoalitionStatement(topic_id=topic.id, position=position,
                               model_used=STATEMENT_VERSION, **statement.model_dump())
            for position, statement in enumerate(extracted)])


def statement_verdict_pipeline(session: Session, chapters: list[str] | None = None) -> None:
    """
    Verdict for each Statement of the given chapters that is engaged enough and lacks one
    from the pinned chat model.

    Purpose: second step of the per-promise verdict (`analyze-statements-command`).

    NOTE: a stored verdict is only stale by model or prompt. Dossiers scraped since do not
    regenerate it.

    Args:
        session: Active database session.
        chapters: chapter titles of the agreement; None for every chapter extracted so far.
    """
    client = get_local_llm_client()
    vectorstore = get_create_chroma_vectorstore(model=OLLAMA_EMBEDDING_MODEL)
    topics = {topic.id: topic for topic in retrieve_coalition_topics(session, chapters)}
    engagement = normalised_engagement(retrieve_coalition_statements(session))
    statements = [s for s in retrieve_coalition_statements(session, list(topics))
                  if engagement[s.id] >= ENGAGEMENT_THRESHOLD]
    stored = retrieve_statement_verdicts(session, [s.id for s in statements])
    passages = {passage.id: passage for source in load_topic_sources(vectorstore, chapters)
                for passage in source.passages}
    filed = retrieve_dossiers_filed_since(session, GOVERNMENT_START, ELIGIBLE_TYPES)
    stages = {dossier.number: text_stage(session, dossier) for dossier in filed}
    eligible = {dossier.number: dossier for dossier in filed
                if counts_towards_statements(dossier, stages[dossier.number])}
    log.info(f"{len(statements)} statements to judge against {len(eligible)} eligible dossiers")
    for statement in statements:
        cached = stored.get(statement.id)
        if cached and cached.model_used == STATEMENT_VERDICT_VERSION:
            continue
        if statement.passage_id not in passages:
            log.warning(f"Statement {statement.id}: passage {statement.passage_id} is no longer "
                        f"in the store; re-extract its Topic")
            continue
        log.info(f"Judging statement {statement.id}: {statement.text[:80]}")
        candidates = retrieve_candidates(vectorstore, statement.text, eligible, stages)
        summaries = {c.dossier.number: get_or_generate_law_summary(session, vectorstore, client,
                                                                   c.dossier)
                     for c in candidates}
        verdict = generate_statement_verdict(
            client,
            StatementUnderReview(text=statement.text,
                                 topic=topics[statement.topic_id].heading_path,
                                 instrument=statement.instrument,
                                 passage=passages[statement.passage_id]),
            candidates, summaries)
        persist_statement_verdict(
            session, statement.id, verdict.assessment, verdict.model_dump_json(),
            STATEMENT_VERDICT_VERSION,
            contributions={eligible[d.number].id: d.contribution for d in verdict.dossiers})


def normalised_engagement(statements: list[CoalitionStatement]) -> dict[int, float]:
    """
    Min-max normalised engagement per Statement id.

    Purpose: the scale the threshold applies to; computed on read from the raw scores.

    NOTE: it is relative to the Statements given (all those stored): 1 is the most engaged
    of them, not an absolute. Extracting another chapter can move a Statement across the
    threshold. When every score is equal the raw scores are returned.
    """
    if not statements:
        return {}
    low = min(s.engagement for s in statements)
    spread = max(s.engagement for s in statements) - low
    # rounded: (0.6 - 0.2) / 0.8 is 0.49999..., which would miss a 0.5 threshold
    return {s.id: round((s.engagement - low) / spread, 6) if spread else s.engagement
            for s in statements}


def topic_verdict_distributions(session: Session,
                                chapters: list[str] | None = None,
                                ) -> list[TopicVerdictDistribution]:
    """How the Statements of each Topic were judged, in the agreement's reading order."""
    topics = retrieve_coalition_topics(session, chapters)
    engagement = normalised_engagement(retrieve_coalition_statements(session))
    statements = retrieve_coalition_statements(session, [topic.id for topic in topics])
    verdicts = retrieve_statement_verdicts(session, [s.id for s in statements])
    distributions = []
    for topic in topics:
        engaged = [s for s in statements
                   if s.topic_id == topic.id and engagement[s.id] >= ENGAGEMENT_THRESHOLD]
        judged = [verdicts[s.id] for s in engaged if s.id in verdicts]
        distributions.append(TopicVerdictDistribution(
            chapter=topic.chapter, heading_path=topic.heading_path,
            assessments=dict(Counter(v.assessment for v in judged if v.assessment)),
            without_assessment=sum(v.assessment is None for v in judged),
            awaiting_verdict=len(engaged) - len(judged),
            below_threshold=sum(s.topic_id == topic.id for s in statements) - len(engaged)))
    return distributions
