"""
Reads the facts CHD open data lacks from a dossier's chd.lu page (#119): commissions,
rapporteurs, vote bulletin links, the dated activities of the procedure, and every document
link (#83: the 'Documents' block and the activity timeline, which holds rapports, PVs and
textes votés).
"""
import re
from dataclasses import dataclass
from datetime import date
from datetime import datetime

import requests
from bs4 import BeautifulSoup

from app.domain_model import ChdDocumentKind
from app.domain_model import document_kind

DEPUTY_LINK = re.compile(r"^/fr/deputy/(?P<id>\d+)$")
_TIMEOUT_S = 30
_BULLETIN_MARK = "Bulletin"
_COMMISSION_HEADINGS = {"Commission", "Commissions"}
_TOGGLE_TEXT = " Bouton graphique servant à afficher"  # a collapsible list's button label
_DOCUMENT_HOST = "https://wdocs-pub.chd.lu/"
_DOC_NUMBER = re.compile(r"^(\d{4}[A-Za-z]?/\d{2}[A-Z]?)\b")  # '8535/16 - …', '8713/01A - …'


@dataclass(frozen=True)
class Activity:
    day: date
    description: str
    actor: str


@dataclass(frozen=True)
class DocumentLink:
    url: str
    label: str  # link text, e.g. '8535/10 - Avis du Conseil d'État'
    kind: ChdDocumentKind
    doc_number: str | None  # '8535/10'; None for PVs, votes and textes votés


@dataclass(frozen=True)
class PageAuthor:
    name: str
    chd_deputy_id: int | None  # from the `/fr/deputy/{id}` link of a deputy author


@dataclass(frozen=True)
class DossierPageFacts:
    authors: list[PageAuthor]
    commission_titles: list[str]
    rapporteur_names: list[str]
    bulletin_urls: list[str]
    activities: list[Activity]
    documents: list[DocumentLink]


def _documents(soup: BeautifulSoup) -> list[DocumentLink]:
    """
    Every chd.lu document link on the page, first label per URL.

    NOTE: one doc number can have two URLs (8535/13: amendments of May and July): the URL is
    the key, the doc number is not.
    """
    documents: dict[str, DocumentLink] = {}
    for link in soup.select(f'a[href^="{_DOCUMENT_HOST}"]'):
        url = link["href"]
        if url in documents:
            continue
        label = " ".join(link.get_text(" ", strip=True).split())
        number = _DOC_NUMBER.match(label)
        documents[url] = DocumentLink(url=url, label=label, kind=document_kind(url),
                                      doc_number=number[1] if number else None)
    return list(documents.values())


def _activities(soup: BeautifulSoup) -> list[Activity]:
    """
    Rows of the 'Date | Description | Intervenant' table, oldest first.

    NOTE: the page renders the table twice (two layouts); the first is read.
    """
    table = next((t for t in soup.select("table")
                  if [th.get_text(strip=True) for th in t.select("th")][:3]
                  == ["Date", "Description", "Intervenant"]), None)
    if table is None:
        return []
    activities = []
    for row in table.select("tbody > tr"):
        cells = [" ".join(td.get_text(" ", strip=True).split())
                 for td in row.find_all("td", recursive=False)]
        if len(cells) >= 3 and cells[1]:
            day = datetime.strptime(cells[0], "%d.%m.%Y").date()
            activities.append(Activity(day, cells[1].split(_TOGGLE_TEXT)[0], cells[2]))
    return sorted(activities, key=lambda a: a.day)


def _authors(soup: BeautifulSoup) -> list[PageAuthor]:
    """
    The 'Auteur' field: a minister, deputy, commission or body ('Claude Meisch'); deputies
    link to their chd.lu page.

    NOTE: with several authors the field is a link ('2 Auteurs') to a modal listing them.
    """
    items = soup.select("#dossier-modal li")
    if not items:
        dt = next((dt for dt in soup.select("dl dt") if dt.get_text(strip=True) == "Auteur"),
                  None)
        items = [dd] if dt and (dd := dt.find_next_sibling("dd")) else []
    authors: dict[str, PageAuthor] = {}
    for item in items:
        link = item.select_one('a[href^="/fr/deputy/"]')
        match = DEPUTY_LINK.match(link["href"]) if link else None
        name = item.get_text(strip=True)
        authors.setdefault(name, PageAuthor(name, int(match["id"]) if match else None))
    return list(authors.values())


def _rapporteur_names(soup: BeautifulSoup) -> list[str]:
    for dt in soup.select("dl dt"):
        if dt.get_text(strip=True) == "Rapporteur" and (dd := dt.find_next_sibling("dd")):
            return [a.get_text(strip=True) for a in dd.select("a")]
    return []


def _commission_titles(soup: BeautifulSoup, rapporteurs: list[str]) -> list[str]:
    """
    Commission links of the 'Commission(s)' block.

    NOTE: chd.lu also renders the rapporteur there as a commission link ('Franz Fayot'),
    so names listed as rapporteur are dropped.
    """
    heading = next((d for d in soup.select("div.font-weight-bold")
                    if d.get_text(strip=True) in _COMMISSION_HEADINGS), None)
    block = heading.find_next_sibling("dl") if heading else None
    if block is None:
        return []
    titles = [a.get_text(strip=True) for a in block.select('a[href^="/fr/commission/"]')]
    return list(dict.fromkeys(t for t in titles if t not in rapporteurs))


def parse_dossier_page(html: str) -> DossierPageFacts:
    soup = BeautifulSoup(html, "html.parser")
    rapporteurs = _rapporteur_names(soup)
    bulletins = [a["href"] for a in soup.select("a[href]")
                 if _BULLETIN_MARK in a["href"] and a["href"].lower().endswith(".pdf")]
    return DossierPageFacts(
        authors=_authors(soup),
        commission_titles=_commission_titles(soup, rapporteurs),
        rapporteur_names=rapporteurs,
        bulletin_urls=list(dict.fromkeys(bulletins)),
        activities=_activities(soup),
        documents=_documents(soup),
    )


def scrape_dossier_page(url: str) -> DossierPageFacts:
    """Facts from one dossier page. TLS stays verified (system CA bundle, see DECISIONS)."""
    response = requests.get(url, timeout=_TIMEOUT_S)
    response.raise_for_status()
    return parse_dossier_page(response.text)
