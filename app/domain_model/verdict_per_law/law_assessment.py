from enum import Enum


class LawAssessment(str, Enum):
    """How far one law delivers the coalition commitments it acts on (per-law verdict)."""
    Delivers = "répond"
    Partial = "répond partiellement"
    Unrelated = "sans lien direct"


class OnhStance(str, Enum):
    """How a law relates to one ONH finding or recommendation."""
    Follows = "suit"
    Contradicts = "va à l'encontre"
    NotAddressed = "non traité"


class TextStage(str, Enum):
    """
    How far a dossier's text has got (#86). Delivery is judged on published or voted text only;
    an amended or tabled text is pending intent.
    """
    Published = "publié"
    Voted = "voté"
    Amended = "amendé"
    Tabled = "déposé"


class ChangeKind(str, Enum):
    """What happened to one provision between the dépôt and the enacted text (#86)."""
    Added = "ajouté"
    Removed = "supprimé"
    Strengthened = "renforcé"
    Weakened = "affaibli"


class ChangeStage(str, Enum):
    """Which amendments brought a change (#86)."""
    GovernmentAmendment = "amendement gouvernemental"
    ParliamentaryAmendment = "amendement parlementaire"
