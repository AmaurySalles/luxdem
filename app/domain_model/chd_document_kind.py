"""
Types of document linked from a chd.lu dossier page, read from the file name (#84):
`<YYYYMMDD>_<Type>[_<n>].pdf`. Link titles vary across eras; the file name suffix does not.
"""
import re
from datetime import date
from datetime import datetime
from enum import Enum

_UPLOAD_DATE = re.compile(r"/(?P<day>\d{8})_[^/]+$")
_FILE_NAME = re.compile(r"/\d{8}_(?P<suffix>[^/_.]+)(?:_\d+)?\.(?:pdf|docx)$", re.IGNORECASE)


class ChdDocumentKind(str, Enum):
    Depot = "Depot"
    Resume = "Resume"
    Avis = "Avis"
    GovernmentAmendment = "AmendementGouvernemental"
    ParliamentaryAmendment = "AmendementParlementaire"
    GovernmentPosition = "PositionGouvernement"
    CommitteeReport = "RapportCommission"
    CommitteeMinutes = "PV"
    VotedText = "TexteVote"
    VoteBulletin = "BulletinVote"
    SecondVoteWaiver = "AccordDispenseSecondVote"
    SeparateVoteRequest = "DemandeVoteSepare"
    Corrigendum = "Corrigendum"
    Other = "Other"


# Suffix variants seen on chd.lu, by kind
_VARIANTS = {
    "Depôt": ChdDocumentKind.Depot,
    "BulletinPremierVote": ChdDocumentKind.VoteBulletin,
    "BulletinVoteSepare": ChdDocumentKind.VoteBulletin,
}


def document_kind(url: str) -> ChdDocumentKind:
    """
    Kind of a chd.lu document from its URL; `Other` for unknown suffixes, verbatims (`…_pdf`)
    and the dossier complet.
    """
    match = _FILE_NAME.search(url)
    if match is None:
        return ChdDocumentKind.Other
    suffix = match["suffix"]
    kinds = {kind.value.lower(): kind for kind in ChdDocumentKind}
    return _VARIANTS.get(suffix) or kinds.get(suffix.lower(), ChdDocumentKind.Other)


def upload_date(url: str) -> date | None:
    """The date in a chd.lu document's file name (`20260720_Avis_3.pdf`); None without one."""
    match = _UPLOAD_DATE.search(url)
    return datetime.strptime(match["day"], "%Y%m%d").date() if match else None
