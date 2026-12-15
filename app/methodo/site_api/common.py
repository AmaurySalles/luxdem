"""
Helpers shared by the read API routes: French dates, chapter slugs, and cited passages with the
title and official URL of their document.
"""
import re
import unicodedata
from datetime import date
from functools import lru_cache

from ecodev_core import logger_get
from langchain_chroma import Chroma
from sqlmodel import Session

from app.methodo.dossier_record import CHD_DOSSIER_URL
from app.methodo.evidence import DocType
from app.methodo.evidence import Passage as EvidencePassage
from app.methodo.evidence import find_citations
from app.methodo.passage_sources import source_documents
from app.methodo.site_api.models import Passage
from app.methodo.site_api.models import PassageKind

log = logger_get(__name__)

_MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
           "octobre", "novembre", "décembre")

# Chapters of the coalition agreement in the order the home page lists them: the analysed one
# first, then the table of contents (`onh_pipeline.COALITION_CHAPTERS` is a set).
CHAPTER_ORDER = (
    "Logement", "État moderne", "Politique européenne et étrangère",
    "Coopération au développement", "Défense", "Finances publiques et fiscalité",
    "Environnement, biodiversité, climat et énergies renouvelables", "Famille et solidarité",
    "Santé", "Sécurité sociale", "Justice", "Sécurité intérieure",
    "Education, enfance et jeunesse, enseignement supérieur et recherche",
    "Agriculture et viticulture", "Économie", "Énergie", "Tourisme", "Travail", "Culture",
    "Migration", "Vivre-ensemble interculturel", "Égalité des chances",
    "Planification du développement du territoire", "Sports",
)
CHAPTER_MINISTERS = {
    "Logement": "Ministre du Logement et de l’Aménagement du territoire",
}

# CHD documents of one dossier: the front end shows them as dossier passages
_DOSSIER_KINDS = {DocType.DOSSIER, DocType.AVIS, DocType.AMENDMENT,
                  DocType.GOVERNMENT_POSITION, DocType.COMMITTEE_REPORT}


def french_date(day: date | None) -> str | None:
    """'1er juillet 2025', '26 novembre 2025'; None stays None."""
    if day is None:
        return None
    first = "1er" if day.day == 1 else str(day.day)
    return f"{first} {_MONTHS[day.month - 1]} {day.year}"


def slugify(name: str) -> str:
    """
    URL slug of a chapter or sub-topic name: 'Égalité des chances' -> 'egalite-des-chances'.

    Purpose: same rule as `slugify` in `frontend/src/lib/api/fixtures/chapters.ts`, so the
    fixture and the API give the same URLs.
    """
    folded = unicodedata.normalize("NFD", name)
    folded = "".join(c for c in folded if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", folded).strip("-")


def fold(text: str) -> str:
    """Lower case without accents, so 'etat' finds 'état'."""
    return slugify(text).replace("-", " ")


def chapter_by_slug(slug: str) -> str | None:
    return next((name for name in CHAPTER_ORDER if slugify(name) == slug), None)


def cited_ids(texts: list[str]) -> list[str]:
    """Passage ids cited in `texts`, each once, in order of appearance."""
    return list(dict.fromkeys(pid for text in texts for pid in find_citations(text)))


@lru_cache(maxsize=1)
def site_vectorstore() -> Chroma | None:
    """
    The collection the cited passages come from, None when it can't be opened.

    Purpose: titles and URLs of cited documents. Without it the routes still answer, with the
    passage id as title.
    """
    from app.constants import BETA_BUNDLE_DIR
    from app.methodo.beta_search import site_retriever
    try:
        return site_retriever(BETA_BUNDLE_DIR).vectorstore
    except Exception as error:  # Chroma or Ollama down: degrade, don't fail the page
        log.warning(f"No vector store for passage sources: {error}")
        return None


def passage_kind(passage_id: str) -> PassageKind:
    doc_type = DocType(passage_id.split("/")[0].split("#")[0])
    if doc_type in _DOSSIER_KINDS:
        return "dossier"
    return doc_type.value  # coalition, onh, law, consolidated_law


def to_site_passages(session: Session,
                     passages: list[EvidencePassage],
                     quotes: dict[str, str] | None = None,
                     ) -> list[Passage]:
    """
    The passages as the front end shows them: verbatim text, document title and official URL.

    Purpose: the evidence panel of the promise and question pages.

    NOTE: `page` is None: chunks carry no page number yet. The front end then links the
    document itself. A coalition passage links config `beta.coalition_url` (the official PDF).

    Args:
        session: Active database session (ONH titles).
        passages: The passages to show, in order.
        quotes: Text to show instead of the whole chunk, by passage id (a Statement's quote).
    """
    from app.constants import COALITION_URL
    quotes = quotes or {}
    vectorstore = site_vectorstore()
    sources = {}
    if vectorstore is not None:
        try:
            sources = source_documents(session, vectorstore, [p.id for p in passages],
                                       COALITION_URL)
        except Exception as error:
            log.warning(f"Passage sources unavailable: {error}")
    result = []
    for passage in passages:
        key = passage.id.split("#")[0]
        source = sources.get(key)
        kind = passage_kind(passage.id)
        result.append(Passage(
            id=passage.id, kind=kind,
            document_title=source.title if source else _fallback_title(key),
            official_url=(source.url if source and source.url
                          else _fallback_url(key, kind, COALITION_URL)),
            page=None, quote=quotes.get(passage.id, passage.text)))
    return result


def _fallback_title(key: str) -> str:
    from app.methodo.passage_sources import COALITION_TITLE
    return COALITION_TITLE if key == DocType.COALITION.value else key


def _fallback_url(key: str, kind: PassageKind, coalition_url: str | None) -> str:
    if kind == "coalition":
        return coalition_url or ""
    if kind in ("dossier", "law"):
        number = key.split("/", 1)[1].split("-")[0]
        return CHD_DOSSIER_URL.format(number=number)
    return ""
