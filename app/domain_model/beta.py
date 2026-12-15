"""
Beta site (#108): the housing topics it publishes, how a verdict is reviewed before publishing,
and the kinds of feedback testers leave.
"""
from enum import Enum


class BetaTopic(str, Enum):
    """
    A housing topic the beta publishes (#100). A law verdict is filed under one or more topics
    by its reviewer.
    """
    AffordableSupply = "création de logements abordables"
    BuildingLand = "terrains à bâtir et aménagement du territoire"
    RentersAndBuyers = "aides au logement et loyers"
    ConstructionCrisis = "relance du secteur de la construction"  # stretch topic 4


class ReviewDecision(str, Enum):
    """A reviewer's decision on one verdict, at one `ReviewLevel`."""
    Approved = "approuvé"
    Rejected = "rejeté"


class ReviewLevel(str, Enum):
    """
    How deep a verdict's review went. A verdict is published from `SourceCheck` on, labelled
    with the deepest level approved.
    """
    SourceCheck = "vérifié par rapport aux sources"  # the team: each claim says what it cites
    Expert = "revu par un expert"  # the topic's observatory (housing: ONH): is it fair


class FeedbackKind(str, Enum):
    """What a tester's feedback on a verdict is about."""
    Wrong = "erroné"
    Missing = "incomplet"
    Unclear = "peu clair"
    Other = "autre"
