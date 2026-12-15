"""
Promises (per-promise verdicts) for the public read API: chapters, sub-topics and statements.

NOTE: only verdicts that pass the automatic source check are public (Darius, 2026-12-15), and
only the Logement chapter is analysed for the demo; the other chapters list with no counts.
"""
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from sqlmodel import Session

from app.db_model.retrievers.verdict_per_promise.statement_retriever import retrieve_coalition_statements  # noqa: E501
from app.db_model.retrievers.verdict_per_promise.statement_retriever import retrieve_coalition_topics  # noqa: E501
from app.db_model.retrievers.verdict_per_promise.statement_retriever import retrieve_statement_verdicts  # noqa: E501
from app.db_model.tables.verdict_per_promise.coalition_statement import CoalitionStatement
from app.db_model.tables.verdict_per_promise.coalition_statement import CoalitionTopic
from app.domain_model import BetaTopic
from app.domain_model import StatementAssessment
from app.domain_model.read_api import AssessmentCounts
from app.methodo.read_api.auto_check import statement_check
from app.methodo.verdict_per_promise.analyzer import StatementVerdictResult

ANALYSED_CHAPTER = "Logement"  # the demo's scope (Darius, 2026-12-15)
LOGEMENT_MINISTER = "Ministre du Logement et de l’Aménagement du territoire"
# Chapters in the front end's order (frontend/src/lib/api/fixtures/chapters.ts)
CHAPTER_NAMES = [
    "Logement", "État moderne", "Politique européenne et étrangère",
    "Coopération au développement", "Défense", "Finances publiques et fiscalité",
    "Environnement, biodiversité, climat et énergies renouvelables", "Famille et solidarité",
    "Santé", "Sécurité sociale", "Justice", "Sécurité intérieure",
    "Education, enfance et jeunesse, enseignement supérieur et recherche",
    "Agriculture et viticulture", "Économie", "Énergie", "Tourisme", "Travail", "Culture",
    "Migration", "Vivre-ensemble interculturel", "Égalité des chances",
    "Planification du développement du territoire", "Sports",
]
# Slugs of the 4 housing sub-topics, as the front end links them
SUB_TOPIC_SLUGS = {
    BetaTopic.AffordableSupply: "logements-abordables",
    BetaTopic.BuildingLand: "terrains-a-batir",
    BetaTopic.RentersAndBuyers: "aides-et-loyers",
    BetaTopic.ConstructionCrisis: "relance-construction",
}
# The Logement sub-sections each housing topic covers (#100, Darius 2026-11-10). The others
# (construction durable, végétalisation, archéologie préventive, formes alternatives, fonds
# citoyen, protection de l'environnement, the chapter's introduction) are deferred: not public.
SUB_TOPICS = {
    "Création de logements abordables": BetaTopic.AffordableSupply,
    "Promoteurs publics et gestion du parc immobilier étatique et communal":
        BetaTopic.AffordableSupply,
    "Soutien des communes dans la création de logements abordables": BetaTopic.AffordableSupply,
    "Association du secteur privé à la création de logements abordables":
        BetaTopic.AffordableSupply,
    "Encouragement de la gestion locative sociale": BetaTopic.AffordableSupply,
    "Location-vente": BetaTopic.AffordableSupply,
    "Logements à destination de populations spécifiques": BetaTopic.AffordableSupply,
    "Impôt foncier et impôt à la mobilisation de terrain": BetaTopic.BuildingLand,
    "Périmètre d'agglomération": BetaTopic.BuildingLand,
    "Densification": BetaTopic.BuildingLand,
    "Remembrement ministériel": BetaTopic.BuildingLand,
    "Simplification et accélération des procédures": BetaTopic.BuildingLand,
    "Aides au Logements": BetaTopic.RentersAndBuyers,
    "Soutien des primo-acquéreurs": BetaTopic.RentersAndBuyers,
    "Dynamisation du marché de la construction à court terme": BetaTopic.ConstructionCrisis,
    "Constructions modulaires": BetaTopic.ConstructionCrisis,
    "Promotion de l'innovation dans le secteur de la construction":
        BetaTopic.ConstructionCrisis,
}
_TITLE_LENGTH = 90


@dataclass(frozen=True)
class PublicStatement:
    """A Statement whose verdict passed the automatic check, with what its pages need."""
    statement: CoalitionStatement
    topic: CoalitionTopic
    sub_topic: BetaTopic
    result: StatementVerdictResult
    assessment: StatementAssessment
    model_used: str
    generated_at: datetime


def slugify(name: str) -> str:
    """The front end's slug of a chapter name (`slugify` in fixtures/chapters.ts)."""
    return re.sub(r"[^a-z0-9]+", "-", _fold(name)).strip("-")


def sub_topic_name(topic: BetaTopic) -> str:
    return topic.value[0].upper() + topic.value[1:]


def statement_title(statement: CoalitionStatement) -> str:
    """A short title: the statement's first sentence, cut at a word under 90 characters."""
    first = re.split(r"(?<=[.;:])\s", statement.text.strip(), maxsplit=1)[0].rstrip(".;:")
    if len(first) <= _TITLE_LENGTH:
        return first
    return first[:_TITLE_LENGTH].rsplit(" ", 1)[0] + " …"


def public_statements(session: Session) -> list[PublicStatement]:
    """
    Statements of the beta's housing sub-sections whose verdict passes the check, in reading
    order.
    """
    topics = {t.id: t for t in retrieve_coalition_topics(session, [ANALYSED_CHAPTER])}
    statements = retrieve_coalition_statements(session, list(topics))
    verdicts = retrieve_statement_verdicts(session, [s.id for s in statements])
    public = []
    for statement in statements:
        stored = verdicts.get(statement.id)
        if stored is None or stored.assessment is None:
            continue
        result = StatementVerdictResult.model_validate_json(stored.result_json)
        if statement_check(result):
            continue
        topic = topics[statement.topic_id]
        sub_topic = sub_topic_of(topic)
        if sub_topic is None:
            continue
        public.append(PublicStatement(statement, topic, sub_topic, result,
                                      stored.assessment, stored.model_used,
                                      stored.generated_at))
    return public


def sub_topic_of(topic: CoalitionTopic) -> BetaTopic | None:
    """The housing topic of a Logement sub-section; None when #100 deferred it."""
    return SUB_TOPICS.get(topic.heading_path.split(" > ", 1)[-1])


def assessment_counts(statements: list[PublicStatement]) -> AssessmentCounts:
    counts = Counter(s.assessment.value for s in statements)
    return AssessmentCounts.model_validate({a.value: counts[a.value]
                                            for a in StatementAssessment})


def _fold(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in folded if not unicodedata.combining(c))
