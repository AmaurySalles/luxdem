"""
Actor names in CHD document titles and government functions (#90): who issued an avis or an
amendment, which ministry a minister ran. No model: titles follow a few fixed forms.

Titles vary across eras ('Avis de la Chambre de Commerce (5.10.2022)', 'Avis de chambre(s)
professionnelle(s) : Chambre de Commerce'); `normalize_alias` makes their names compare equal.
"""
import re
from dataclasses import dataclass

from app.domain_model.actor import ActorKind
from app.domain_model.deputy_names import normalize_name

_TITLE = re.compile(r"^(?:m|mme|madame|monsieur|mr)\.?\s+", re.IGNORECASE)
_DOC_NUMBER_PREFIX = re.compile(r"^\S+ - ")
_TRAILING_DATE = re.compile(r"\s*\(\d{1,2}\.\d{1,2}\.\d{4}\)\s*$")
_AVIS_PREFIX = re.compile(
    r"^(?:(?:deuxième|troisième)\s+)?avis(?:\s+complémentaire)?"
    r"(?:\s+de\s+chambre\(s\)\s+professionnelle\(s\))?\s*:?\s*"
    r"(?:de\s+la\s+|du\s+|de\s+l'|des\s+|de\s+)?", re.IGNORECASE)
_CONSEIL_ETAT = re.compile(r"conseil d'[ée]tat", re.IGNORECASE)
_COMMITTEE_NAME = re.compile(r"^(?:Sous-)?Commission\b", re.IGNORECASE)
_BODY_NAME = re.compile(r"^(?:Cour|Conseil|Chambre|Conférence|Bureau)\b")
_COMMITTEES = re.compile(r"(?:commission\(s\)|parlementaire)\s*:\s*(?P<titles>.+?)"
                         r"(?:\s+Rapporteur\(s\)\s*:.*)?$")
_MINISTRY_FUNCTION = re.compile(
    r"^(?:Ministre(?:\s+délégué(?:e)?)?|Secrétaire d['’][ÉE]tat)\s+"
    r"(?:auprès du Premier ministre, chargée?\s+)?"
    r"(?P<portfolio>(?:(?:de la|des|du|aux|au|à la|à)\s|(?:de l|à l)['’]).+)$")

# 'Ministre délégué au Tourisme' runs the 'Ministère du Tourisme'
_OF = {"à la ": "de la ", "à l'": "de l'", "à l’": "de l’", "aux ": "des ", "au ": "du ",
       "à ": "de "}
_TO = re.compile(r"\b(?:à la |à l'|à l’|aux |au |à )")

CONSEIL_ETAT = "Conseil d'État"
# The five chambres professionnelles; other bodies issuing avis are `other_body`
CHAMBRES = ("Chambre de Commerce", "Chambre des Métiers", "Chambre des Salariés",
            "Chambre des Fonctionnaires et Employés publics", "Chambre d'Agriculture")
# Name variants of one body, beyond case and accents (canonical name first seen wins otherwise)
BODY_VARIANTS = {
    "Fédération des acteurs du secteur social":
        "Fédération des acteurs du secteur social au Luxembourg",
}


@dataclass(frozen=True)
class ActorName:
    kind: ActorKind
    name: str


def normalize_alias(name: str) -> str:
    """
    Lookup key of a name: no title, casefolded, accent-free, words sorted, so 'Mme Stéphanie
    WEYDERT', 'Weydert Stéphanie' and 'Stéphanie Weydert' compare equal.
    """
    folded = normalize_name(_TITLE.sub("", name.strip()).replace("’", "'"))
    return " ".join(sorted(folded.split()))


def avis_issuer(label: str) -> ActorName:
    """The body that issued an avis, from its chd.lu title."""
    title = _TRAILING_DATE.sub("", _DOC_NUMBER_PREFIX.sub("", label)).strip()
    if _CONSEIL_ETAT.search(title):
        return ActorName(ActorKind.ConseilEtat, CONSEIL_ETAT)
    name = _AVIS_PREFIX.sub("", title).strip()
    name = BODY_VARIANTS.get(name, name)
    chambres = {normalize_alias(c): c for c in CHAMBRES}
    chambre = chambres.get(normalize_alias(name))
    if chambre is not None:
        return ActorName(ActorKind.Chamber, chambre)
    return ActorName(ActorKind.OtherBody, name[:1].upper() + name[1:])


def author_name(name: str) -> ActorName:
    """A dossier author: mostly a minister or deputy, sometimes a commission or a body."""
    if _CONSEIL_ETAT.search(name):
        return ActorName(ActorKind.ConseilEtat, CONSEIL_ETAT)
    if _COMMITTEE_NAME.match(name):
        return ActorName(ActorKind.Committee, name)
    if _BODY_NAME.match(name):
        return ActorName(ActorKind.OtherBody, name)
    return ActorName(ActorKind.Person, name)


def committee_titles(label: str) -> list[str]:
    """
    Committees named in a parliamentary amendment or rapport title ('Amendement parlementaire :
    Commission du Logement…', 'Rapport de commission(s) : A; B Rapporteur(s) : …'); empty when
    the title is something else (an activity text of the timeline).
    """
    match = _COMMITTEES.search(_DOC_NUMBER_PREFIX.sub("", label))
    if match is None:
        return []
    return [title.strip() for title in match["titles"].split(";") if title.strip()]


def ministry_name(function: str) -> str | None:
    """
    'Ministère du Logement' from 'Ministre du Logement' (also 'Ministre délégué au Tourisme',
    'Secrétaire d'État au Logement'); None for functions without a ministry of their own
    ('Vice-Premier ministre').

    NOTE: the Premier ministre and the Ministre d'État run the Ministère d'État.
    """
    function = " ".join(function.split())
    if function in ("Premier ministre", "Ministre d'État", "Premier ministre, ministre d'État"):
        return "Ministère d'État"
    match = _MINISTRY_FUNCTION.match(function)
    if match is None:
        return None
    portfolio = _TO.sub(lambda m: _OF[m[0]], match["portfolio"])
    return f"Ministère {portfolio}"
