"""
Legilux Akoma Ntoso XML → one text per article of the published law (#112).

The XML is the Journal officiel original (`…/jo/fr/xml`): pre-1.0 namespace (CSD13) plus an
`scl:` extension. It has no pages, so the article number is the citation anchor.

NOTE:
    - Amending laws quote whole articles of the law they amend (`<embeddedStructure>`): only
      top-level articles are units; quoted ones stay inside the article that inserts them.
    - List numbers are not in the text: `<ol scl:symbol="1°">` gives the first label and its
      style, so `<li>` labels are generated. `custom` lists carry their labels in the text.
    - Consolidations (`…/consolide/…`, #140) keep struck-out words in `<del>` and repealed
      articles or items as `style="del"`: both are left out, as is the `scl:` metadata each
      article starts with. Repealed articles carry their end date in the id (`art_6_20240801`).
"""
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

AKN = "{http://docs.oasis-open.org/legaldocml/ns/akn/3.0/CSD13}"
SCL = "{http://www.scl.lu}"
SCL_SYMBOL = f"{SCL}symbol"
# Elements that start a new line in the article text
_BLOCK_TAGS = {f"{AKN}{tag}" for tag in ("num", "heading", "p", "li", "tr", "alinea",
                                         "paragraph", "article", "content")}
_ROMAN = ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x",
          "xi", "xii", "xiii", "xiv", "xv", "xvi", "xvii", "xviii", "xix", "xx")
_SYMBOL = re.compile(r"(?P<prefix>«\s*)?(?P<start>\d+|[ivx]+|[a-z])(?P<suffix>\W*)$")


@dataclass(frozen=True)
class LawArticle:
    anchor: str  # citation anchor: `1` for `Art. 1er`, `12bis`
    heading_path: str  # enclosing chapter/section headings, ' > '-joined
    text: str


def parse_law_articles(xml: bytes) -> list[LawArticle]:
    """
    Top-level articles of a Legilux law, in order, as plain text.

    Purpose: chunks of the published law in `law_pipeline`, one per article.
    """
    body = ET.fromstring(xml).find(f".//{AKN}body")
    if body is None:
        raise ValueError("Akoma Ntoso document has no <body>")
    articles: list[LawArticle] = []
    _collect_articles(body, [], articles)
    return articles


def _collect_articles(element: ET.Element, headings: list[str],
                      articles: list[LawArticle]) -> None:
    for child in element:
        if child.tag == f"{AKN}article":
            if _is_struck(child):
                continue
            articles.append(LawArticle(anchor=article_anchor(child),
                                       heading_path=" > ".join(headings),
                                       text=_element_text(child)))
        elif child.tag != f"{AKN}embeddedStructure":
            title = _division_title(child)
            _collect_articles(child, [*headings, title] if title else headings, articles)


def article_anchor(article: ET.Element) -> str:
    """
    `art_1er` → `1`, `art_12bis` → `12bis`; falls back to the `Art. …` number.

    NOTE: a single-article law (`Article unique`, id `article_unique`) is anchored `1`, since
    citation ids need a number after `#`.
    """
    if article.get("id") == "article_unique":
        return "1"
    raw = re.sub(r"_\d{8}$", "", article.get("id", "")).removeprefix("art_")
    if not raw:
        num = article.find(f"{AKN}num")
        raw = re.sub(r"(?i)^\W*art\.?\s*", "", "".join(num.itertext()) if num is not None else "")
    # hyphens kept: the Code civil has both 175-1 and 1751
    anchor = re.sub(r"[^\w-]+|_", "", raw).strip("-")
    anchor = re.sub(r"^(\d+)er$", r"\1", anchor)
    if not anchor[:1].isdigit():
        raise ValueError(f"Article without a number: {ET.tostring(article)[:200]!r}")
    return anchor


def _division_title(element: ET.Element) -> str:
    """'Chapitre 1er - Modification de …' for a chapter/section, '' for anything else."""
    num = element.find(f"{AKN}num")
    heading = element.find(f"{AKN}heading")
    parts = [_inline_text(part) for part in (num, heading) if part is not None]
    return " - ".join(part for part in parts if part)


def _element_text(element: ET.Element) -> str:
    lines: list[str] = []
    _append_text(element, lines, label="")
    return "\n".join(line for line in (" ".join(raw.split()) for raw in lines) if line)


def _append_text(element: ET.Element, lines: list[str], label: str) -> None:
    if element.tag in _BLOCK_TAGS or not lines:
        lines.append(label)
    elif element.tag == f"{AKN}td":
        lines[-1] += " | "
    lines[-1] += element.text or ""
    labels = iter(_list_labels(element) or []) if element.tag == f"{AKN}ol" else iter([])
    for child in element:
        # a repealed item keeps its number: the next one is still `b)`
        child_label = next(labels, "") if child.tag == f"{AKN}li" else ""
        if child.tag == f"{AKN}br":
            lines.append("")
        elif not (_is_struck(child) or child.tag.startswith(SCL)):
            _append_text(child, lines, f"{child_label} " if child_label else "")
        lines[-1] += child.tail or ""


def _is_struck(element: ET.Element) -> bool:
    """Deleted wording, or a repealed article or list item, of a consolidation."""
    return element.tag == f"{AKN}del" or element.get("style") == "del"


def _list_labels(ol: ET.Element) -> list[str] | None:
    """Labels of the `<li>` children (`1°`, `2°`, … / `a)`, `b)` / `i.`, `ii.`), None if custom."""
    match = _SYMBOL.match(ol.get(SCL_SYMBOL, "").strip())
    if match is None:
        return None
    prefix = "« " if match["prefix"] else ""
    start, suffix = match["start"], match["suffix"]
    count = len(ol.findall(f"{AKN}li"))
    if start.isdigit():
        values = [str(int(start) + i) for i in range(count)]
    elif start == "i" or len(start) > 1:  # a single 'v' or 'x' is read as a letter
        offset = _ROMAN.index(start)
        values = [_ROMAN[(offset + i) % len(_ROMAN)] for i in range(count)]
    else:
        values = [chr(ord(start) + i) for i in range(count)]
    return [f"{prefix}{value}{suffix}" for value in values]


def _inline_text(element: ET.Element) -> str:
    return " ".join("".join(element.itertext()).split())
