"""The coalition tracker for the public read API: chapters, a chapter's page, a promise's page."""
from datetime import datetime
from datetime import timezone

from langchain_chroma import Chroma
from sqlmodel import select
from sqlmodel import Session

from app.db_model.tables.dossier import Dossier
from app.domain_model import BetaTopic
from app.domain_model.read_api import ChapterDetail
from app.domain_model.read_api import ChapterRef
from app.domain_model.read_api import ChapterSummary
from app.domain_model.read_api import LawContribution
from app.domain_model.read_api import StatementCard
from app.domain_model.read_api import StatementDetail
from app.domain_model.read_api import StatementSquare
from app.domain_model.read_api import SubTopic
from app.methodo.evidence import find_citations
from app.methodo.read_api.laws import law_card
from app.methodo.read_api.laws import law_list
from app.methodo.read_api.passages import read_api_passages
from app.methodo.read_api.promises import ANALYSED_CHAPTER
from app.methodo.read_api.promises import assessment_counts
from app.methodo.read_api.promises import CHAPTER_NAMES
from app.methodo.read_api.promises import LOGEMENT_MINISTER
from app.methodo.read_api.promises import ListedStatement
from app.methodo.read_api.promises import slugify
from app.methodo.read_api.promises import statement_title
from app.methodo.read_api.promises import SUB_TOPIC_SLUGS
from app.methodo.read_api.promises import sub_topic_name

_MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
           "septembre", "octobre", "novembre", "décembre"]
_INSTRUMENT_NONE = "non précisé"


def chapter_summaries(statements: list[ListedStatement]) -> list[ChapterSummary]:
    """The 24 chapters; only the analysed one has counts (of shown verdicts) and squares."""
    analysed = any(s.shown for s in statements)
    return [ChapterSummary(slug=slugify(name), name=name,
                           minister=LOGEMENT_MINISTER if name == ANALYSED_CHAPTER else None,
                           analysed=name == ANALYSED_CHAPTER and analysed,
                           counts=(assessment_counts(statements)
                                   if name == ANALYSED_CHAPTER and analysed else None),
                           statements=[_square(s) for s in statements]
                           if name == ANALYSED_CHAPTER else [])
            for name in CHAPTER_NAMES]


def chapter_detail(session: Session, slug: str,
                   statements: list[ListedStatement]) -> ChapterDetail | None:
    """The analysed chapter's page; None for an unknown slug or a chapter with no verdicts."""
    if slug != slugify(ANALYSED_CHAPTER) or not any(s.shown for s in statements):
        return None
    laws = law_list(session, statements)
    return ChapterDetail(
        slug=slug, name=ANALYSED_CHAPTER, minister=LOGEMENT_MINISTER,
        updated_at=_french_date(max(s.generated_at for s in statements)),
        counts=assessment_counts(statements),
        sub_topics=[SubTopic(slug=SUB_TOPIC_SLUGS[topic], name=sub_topic_name(topic),
                             counts=assessment_counts(of_topic),
                             statements=[_square(s) for s in of_topic])
                    for topic in BetaTopic
                    if (of_topic := [s for s in statements if s.sub_topic is topic])],
        statements=[StatementCard(id=s.statement.id, title=statement_title(s.statement),
                                  text=s.statement.text, assessment=s.assessment,
                                  review=s.review, sub_topic=sub_topic_name(s.sub_topic),
                                  law_count=len(s.result.dossiers) if s.shown else 0)
                    for s in statements],
        laws=laws, law_total=len(laws))


def statement_detail(session: Session, vectorstore: Chroma, statement_id: int,
                     statements: list[ListedStatement], coalition_url: str | None,
                     ) -> StatementDetail | None:
    """
    A listed promise's page, None if it is unknown. A verdict not shown leaves the conclusion
    null and the analysis, gaps and laws empty; the page then cites the agreement only.
    """
    public = next((s for s in statements if s.statement.id == statement_id), None)
    if public is None:
        return None
    result = public.result
    shown_dossiers = result.dossiers if public.shown else []
    dossiers = {d.number: d for d in session.exec(select(Dossier).where(
        Dossier.number.in_([c.number for c in shown_dossiers])))}
    texts = ([result.conclusion, result.analysis_text, *result.gaps_identified,
              *(c.contribution for c in shown_dossiers)] if public.shown else [])
    cited = dict.fromkeys([public.statement.passage_id,
                           *(pid for text in texts for pid in find_citations(text))])
    passages = [p for p in result.passages if p.id in cited]
    engagement, verifiability = public.statement.engagement, public.statement.verifiability
    return StatementDetail(
        id=public.statement.id,
        chapter=ChapterRef(slug=slugify(ANALYSED_CHAPTER), name=ANALYSED_CHAPTER),
        sub_topic=sub_topic_name(public.sub_topic), title=statement_title(public.statement),
        text=public.statement.text, coalition_passage_id=public.statement.passage_id,
        instrument=(public.statement.instrument.value if public.statement.instrument
                    else _INSTRUMENT_NONE),
        engagement="fort" if engagement >= 0.67 else "moyen" if engagement >= 0.34 else "faible",
        verifiability=("forte" if verifiability >= 0.67
                       else "moyenne" if verifiability >= 0.34 else "faible"),
        assessment=public.assessment, review=public.review,
        conclusion=result.conclusion if public.shown else None,
        analysis=[result.analysis_text] if public.shown else [],
        gaps=result.gaps_identified if public.shown else [],
        laws=[LawContribution(**law_card(session, dossiers[c.number]).model_dump(),
                              contribution=c.contribution)
              for c in shown_dossiers if c.number in dossiers],
        passages=read_api_passages(session, vectorstore, passages, coalition_url),
        model=public.model_used, documents_consulted=len(result.candidates_considered))


def _square(statement: ListedStatement) -> StatementSquare:
    return StatementSquare(id=statement.statement.id, assessment=statement.assessment,
                           title=statement_title(statement.statement))


def _french_date(when: datetime) -> str:
    when = when.astimezone(timezone.utc) if when.tzinfo else when
    return f"{when.day} {_MONTHS[when.month - 1]} {when.year}"
