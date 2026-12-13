"""
The documents consulted and the sources not consulted yet (#138, #153), stated with every
no-evidence answer: « Aucune trace dans les documents consultés » means nothing unless the
reader knows what was searched.

Computed from the chunk metadata of the collection, so it follows each ingest: doc count,
dossier number range and date range per doc type, and the sources not consulted yet.
"""
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any  # chunk metadata, as Chroma stores it

from langchain_chroma import Chroma

from app.methodo.evidence import doc_key
from app.methodo.evidence import DocType

# (singular, plural), in the order the scope lists them
_LABELS = {
    DocType.DOSSIER: ("dossier de la Chambre", "dossiers de la Chambre"),
    DocType.LAW: ("loi publiée ou texte voté", "lois publiées ou textes votés"),
    DocType.CONSOLIDATED_LAW: ("texte en vigueur (version consolidée de Legilux)",
                               "textes en vigueur (versions consolidées de Legilux)"),
    DocType.AMENDMENT: ("amendement", "amendements"),
    DocType.AVIS: ("avis", "avis"),
    DocType.COMMITTEE_REPORT: ("rapport de commission", "rapports de commission"),
    DocType.GOVERNMENT_POSITION: ("prise de position du Gouvernement",
                                  "prises de position du Gouvernement"),
    DocType.ONH: ("publication de l'Observatoire de l'Habitat",
                  "publications de l'Observatoire de l'Habitat"),
    DocType.COALITION: ("accord de coalition 2023-2028", "accords de coalition"),
}
# The date a doc type is ranged by, and the verb that introduces it
_DATES = {DocType.DOSSIER: ("deposit_date", "déposés"),
          DocType.LAW: ("publication_date", "publiées")}
_NUMBERED = {DocType.DOSSIER}
# Sources with no doc type yet: each ingest ticket removes its own (#142–#146)
SCOPE_PREFIX = "Documents consultés :"
NOT_INGESTED = ("questions parlementaires", "procès-verbaux des commissions",
                "motions et résolutions", "débats en séance plénière")


@dataclass(frozen=True)
class SourceScope:
    doc_type: DocType
    doc_count: int
    numbers: tuple[int, int] | None  # lowest and highest dossier number
    dates: tuple[date, date] | None

    def describe(self) -> str:
        singular, plural = _LABELS[self.doc_type]
        details = []
        if self.numbers:
            details.append(f"n° {self.numbers[0]} à {self.numbers[1]}")
        if self.dates:
            verb = _DATES[self.doc_type][1]
            details.append(f"{verb} du {self.dates[0]:%d/%m/%Y} au {self.dates[1]:%d/%m/%Y}")
        label = singular if self.doc_count == 1 else plural
        return f"{self.doc_count} {label}" + (f" ({', '.join(details)})" if details else "")


@dataclass(frozen=True)
class ConsultedDocuments:
    sources: list[SourceScope]  # doc types with at least one chunk
    absent: list[str]  # French labels of sources not consulted yet

    def describe(self) -> str:
        """
        The scope as one French paragraph.

        Purpose: shown with every abstaining part of a citizen answer and given to the
        answer prompt (`question_answer`).
        """
        searched = " ; ".join(source.describe() for source in self.sources)
        return f"{SCOPE_PREFIX} {searched}. Pas encore consultés : {', '.join(self.absent)}."


def consulted_documents(metadatas: Iterable[dict[str, Any]]) -> ConsultedDocuments:
    """The scope of a collection, from the metadata of all its chunks."""
    docs: dict[DocType, dict[str, dict[str, Any]]] = {t: {} for t in _LABELS}
    for metadata in metadatas:
        doc_type = DocType(metadata["doc_type"])
        docs.setdefault(doc_type, {}).setdefault(doc_key(metadata), metadata)
    sources = [_source_scope(t, list(docs[t].values())) for t in _LABELS if docs[t]]
    absent = [_LABELS[t][1] for t in _LABELS if not docs[t]] + list(NOT_INGESTED)
    return ConsultedDocuments(sources=sources, absent=absent)


def load_consulted_documents(vectorstore: Chroma) -> ConsultedDocuments:
    """The scope of the live collection (reads every chunk's metadata)."""
    return consulted_documents(vectorstore.get(include=["metadatas"])["metadatas"])


def _source_scope(doc_type: DocType, docs: list[dict[str, Any]]) -> SourceScope:
    numbers = sorted(int(d["number"]) for d in docs if str(d.get("number", "")).isdigit())
    date_field = _DATES.get(doc_type, ("",))[0]
    dates = sorted(date.fromisoformat(str(d[date_field])[:10]) for d in docs
                   if d.get(date_field))
    return SourceScope(doc_type=doc_type, doc_count=len(docs),
                       numbers=(numbers[0], numbers[-1]) if numbers and doc_type in _NUMBERED
                       else None,
                       dates=(dates[0], dates[-1]) if dates else None)
