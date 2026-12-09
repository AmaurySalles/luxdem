"""
Which dossiers may count towards a Statement of the coalition agreement, and the ones closest
to a given Statement.
"""
from dataclasses import dataclass
from datetime import date

from ecodev_core import logger_get
from langchain_chroma import Chroma

from app.db_model.tables.dossier import Dossier
from app.domain_model import TextStage
from app.methodo.evidence import DocType
from app.methodo.evidence import Passage
from app.methodo.evidence import retrieve_documents
from app.methodo.evidence import retrieve_dossier_passages
from app.methodo.text_stage import ENACTED_STAGES

log = logger_get(__name__)

# The Frieden-Bettel government took office: the agreement is its promise, so a bill filed
# by the previous government is not its action, even when voted later.
GOVERNMENT_START = date(2023, 11, 17)
_PROJET_DE_LOI = "Projet de loi"
_PROPOSITION_DE_LOI = "Proposition de loi"
_PROJET_DE_REGLEMENT = "Projet de règlement grand-ducal"
# As chd.lu writes them in `dossier.type`. Debates, activity reports and revisions of the
# Chamber's own rules are not legal texts.
ELIGIBLE_TYPES = [_PROJET_DE_LOI, _PROPOSITION_DE_LOI, _PROJET_DE_REGLEMENT]
N_CANDIDATES = 8
# a Statement is one sentence: more chunks are needed than for a topic to reach 8 dossiers
_FETCH_K = 200


@dataclass(frozen=True)
class CandidateDossier:
    """
    A dossier that may act on a Statement, with its passages closest to it: of its enacted text
    (published law, else texte voté) when it has one, else of its dépôt.
    """
    dossier: Dossier
    text_stage: TextStage
    passages: list[Passage]

    @property
    def is_published(self) -> bool:
        """Only a published law counts as delivery; any other stage is pending at most."""
        return self.text_stage is TextStage.Published


def counts_towards_statements(dossier: Dossier, stage: TextStage) -> bool:
    """
    True if the dossier may count towards a Statement of the coalition agreement.

    Purpose: the eligibility rule of the per-promise verdict (see DECISIONS.md), applied by
    `pipeline.statement_verdict_pipeline` to the dossiers filed since the Government took office.

    NOTE: a deputies' bill (proposition de loi) counts only once published. Pending, it is
    not the Government's action, often the opposition's; published, it changed the law.
    """
    if dossier.deposit_date is None or dossier.deposit_date < GOVERNMENT_START:
        return False
    if dossier.type == _PROPOSITION_DE_LOI:
        return stage is TextStage.Published
    return dossier.type in ELIGIBLE_TYPES


def retrieve_candidates(vectorstore: Chroma, query: str, eligible: dict[str, Dossier],
                        stages: dict[str, TextStage],
                        n_candidates: int = N_CANDIDATES) -> list[CandidateDossier]:
    """
    The eligible dossiers whose dépôt passages are closest to `query`, best first, each read
    in its enacted text when it has one (#86).

    NOTE: the dépôt picks the candidates, since every dossier has one; a law's enacted text
    then replaces it, as delivery is judged on what passed, not on what was proposed.
    """
    if not eligible:
        return []
    docs = retrieve_documents(vectorstore, query, DocType.DOSSIER, n_candidates,
                              fetch_k=_FETCH_K, where={"number": {"$in": sorted(eligible)}})
    return [_read_in_enacted_text(vectorstore, query, eligible[doc.metadata["number"]],
                                  stages[doc.metadata["number"]], doc.passages)
            for doc in docs]


def _read_in_enacted_text(vectorstore: Chroma, query: str, dossier: Dossier, stage: TextStage,
                          depot_passages: list[Passage]) -> CandidateDossier:
    """The candidate with its enacted text's passages in place of the dépôt's, if embedded."""
    if stage not in ENACTED_STAGES:
        return CandidateDossier(dossier, stage, depot_passages)
    enacted = retrieve_dossier_passages(vectorstore, query, dossier.number, len(depot_passages),
                                        doc_type=DocType.LAW)
    if not enacted:
        log.warning(f"#{dossier.number} is {stage.value} but its text is not embedded; "
                    f"reading its dépôt")
    return CandidateDossier(dossier, stage, enacted or depot_passages)
