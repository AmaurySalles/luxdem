"""
Legilux client (#112): which law each CHD dossier became, and that law's Akoma Ntoso XML.

- Link: the SPARQL endpoint stores the CHD number on every draft (`jolux:parliamentDraftId`)
  and the law it resulted in (`hasResultingLegalResource`); 1:1 for dossiers 8000+ (#85).
- Files: the `/jo` original from `legilux.public.lu/filestore` (CC BY 4.0, Ministère d'État –
  Service central de législation). robots.txt disallows `/filestore` on `data.legilux…`, not
  on `legilux.public.lu`; an honest User-Agent, since a spoofed browser one got 403.
"""
import csv
import io
from dataclasses import dataclass
from datetime import date

import requests

SPARQL_URL = "https://data.legilux.public.lu/sparqlendpoint"
FILESTORE_URL = "https://legilux.public.lu/filestore"
DATA_HOST = "http://data.legilux.public.lu/"
HEADERS = {"User-Agent": "luxdem (+https://github.com/AmaurySalles/luxdem)"}
TIMEOUT_S = 60

_LAWS_QUERY = """PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT ?chd ?law ?title ?dateDocument ?publicationDate ?dateEntryInForce WHERE {{
  VALUES ?chd {{ {numbers} }}
  ?draft jolux:parliamentDraftId ?chd ;
         jolux:hasResultingLegalResource ?law .
  OPTIONAL {{ ?law jolux:isRealizedBy/jolux:title ?title }}
  OPTIONAL {{ ?law jolux:dateDocument ?dateDocument }}
  OPTIONAL {{ ?law jolux:publicationDate ?publicationDate }}
  OPTIONAL {{ ?law jolux:dateEntryInForce ?dateEntryInForce }}
}}"""


@dataclass(frozen=True)
class PublishedLaw:
    dossier_number: str
    eli: str  # e.g. `eli/etat/leg/loi/2026/09/07/a476/jo`
    title: str
    date_document: date | None
    publication_date: date | None
    entry_into_force: date | None

    @property
    def xml_url(self) -> str:
        """`…/filestore/eli/…/a476/jo/fr/xml/eli-…-a476-jo-fr-xml.xml`."""
        return f"{FILESTORE_URL}/{self.eli}/fr/xml/{self.eli.replace('/', '-')}-fr-xml.xml"


def fetch_published_laws(dossier_numbers: list[str]) -> list[PublishedLaw]:
    """
    The published law of each dossier that has one; dossiers not yet published are left out.

    Purpose: links dossiers to laws in `law_pipeline`; re-run to pick up new publications.
    """
    if not dossier_numbers:
        return []
    values = " ".join(f'"{number}"' for number in dossier_numbers)
    response = requests.post(SPARQL_URL, data={"query": _LAWS_QUERY.format(numbers=values)},
                             headers={**HEADERS, "Accept": "text/csv"}, timeout=TIMEOUT_S)
    response.raise_for_status()
    laws: dict[str, PublishedLaw] = {}
    # a law may have several titles or dates (corrigenda): keep the first row per dossier
    for row in csv.DictReader(io.StringIO(response.text)):
        laws.setdefault(row["chd"], PublishedLaw(
            dossier_number=row["chd"],
            eli=row["law"].removeprefix(DATA_HOST),
            title=row["title"].replace("\\n", " ").strip(),
            date_document=_parse_date(row["dateDocument"]),
            publication_date=_parse_date(row["publicationDate"]),
            entry_into_force=_parse_date(row["dateEntryInForce"]),
        ))
    return list(laws.values())


def fetch_law_xml(law: PublishedLaw) -> bytes:
    response = requests.get(law.xml_url, headers=HEADERS, timeout=TIMEOUT_S)
    response.raise_for_status()
    return response.content


def _parse_date(value: str) -> date | None:
    return date.fromisoformat(value[:10]) if value else None
