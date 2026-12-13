"""Value types of the per-promise verdict: a coalition Statement and the verdict on it."""
from enum import Enum


class Instrument(str, Enum):
    """
    How a Statement of the coalition agreement would be carried out.

    NOTE: it never filters what is judged; it decides what an absence of laws means. Only a
    Legislation statement no law acts on is "sans suite"; the others may have been delivered
    by means the documents consulted do not hold yet (budgets, règlements, agencies).
    """
    Legislation = "législation"
    Regulation = "réglementation"
    Funding = "financement"
    Investment = "investissement"
    Study = "étude"
    Institution = "institution"
    Other = "autre"


class StatementAssessment(str, Enum):
    """How far the laws filed since the Government took office deliver one Statement."""
    Delivered = "tenu"
    Partial = "partiellement tenu"
    InProgress = "en cours"
    NoAction = "sans suite"
    Unverifiable = "non vérifiable"
