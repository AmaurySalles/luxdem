"""
Which dossiers may count towards a Statement of the coalition agreement, and the ones closest
to a given Statement.
"""
from dataclasses import dataclass
from datetime import date

from langchain_chroma import Chroma

from app.db_model.tables.dossier import Dossier
from app.domain_model import DossierStatus
from app.methodo.evidence import DocType
from app.methodo.evidence import Passage
from app.methodo.evidence import retrieve_documents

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
    """A dossier that may act on a Statement, with its passages closest to it."""
    dossier: Dossier
    passages: list[Passage]

    @property
    def is_published(self) -> bool:
        """Only a published law counts as delivery; any other status is pending at most."""
        return self.dossier.status is DossierStatus.Publie


def counts_towards_statements(dossier: Dossier) -> bool:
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
        return dossier.status is DossierStatus.Publie
    return dossier.type in ELIGIBLE_TYPES


def retrieve_candidates(vectorstore: Chroma, query: str, eligible: dict[str, Dossier],
                        n_candidates: int = N_CANDIDATES) -> list[CandidateDossier]:
    """The eligible dossiers whose passages are closest to `query`, best first."""
    if not eligible:
        return []
    docs = retrieve_documents(vectorstore, query, DocType.DOSSIER, n_candidates,
                              fetch_k=_FETCH_K, where={"number": {"$in": sorted(eligible)}})
    return [CandidateDossier(eligible[doc.metadata["number"]], doc.passages) for doc in docs]
