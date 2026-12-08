"""
Actors of a dossier (#90): anyone who authors, amends, advises on or votes on it.
"""
from enum import Enum


class ActorKind(str, Enum):
    Person = "person"
    Party = "party"
    Government = "government"
    Ministry = "ministry"
    Committee = "committee"
    ConseilEtat = "conseil_etat"
    Chamber = "chamber"  # chambre professionnelle
    OtherBody = "other_body"


class DossierRoleKind(str, Enum):
    """A person's role on a dossier, from its chd.lu page (#86)."""
    Author = "author"
    Rapporteur = "rapporteur"
