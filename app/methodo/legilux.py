"""
Legilux client (#112): which law each CHD dossier became, and that law's Akoma Ntoso XML.

- Link: the SPARQL endpoint stores the CHD number on every draft (`jolux:parliamentDraftId`)
  and the law it resulted in (`hasResultingLegalResource`); 1:1 for dossiers 8000+ (#85).
- Files: the `/jo` original from `legilux.public.lu/filestore` (CC BY 4.0, Ministère d'État –
  Service central de législation). robots.txt disallows `/filestore` on `data.legilux…`, not
  on `legilux.public.lu`; an honest User-Agent, since a spoofed browser one got 403.
- Consolidations (#140): the current text of a base law is its one `jolux:Consolidation`
  that `isMemberOf` it with status `applicable` (docs/research/legilux-consolidated-laws.md);
  a law never amended has none, and its `/jo` original is current.
"""
import csv
import io
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import requests

SPARQL_URL = "https://data.legilux.public.lu/sparqlendpoint"
FILESTORE_URL = "https://legilux.public.lu/filestore"
DATA_HOST = "http://data.legilux.public.lu/"
HEADERS = {"User-Agent": "luxdem (+https://github.com/AmaurySalles/luxdem)"}
TIMEOUT_S = 60
FETCH_DELAY_S = 1.0  # between filestore downloads: be polite to Legilux
_APPLICABLE = "http://data.legilux.public.lu/resource/authority/application-status/applicable"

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


_CURRENT_VERSIONS_QUERY = """PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT ?base ?current ?applicableFrom WHERE {{
  VALUES ?base {{ {bases} }}
  OPTIONAL {{
    ?current jolux:isMemberOf ?base ; a jolux:Consolidation ;
             jolux:inForceStatus <{applicable}> ;
             jolux:dateApplicability ?applicableFrom .
  }}
}}"""


def filestore_xml_url(eli: str) -> str:
    """`…/filestore/eli/…/a476/jo/fr/xml/eli-…-a476-jo-fr-xml.xml`."""
    return f"{FILESTORE_URL}/{eli}/fr/xml/{eli.replace('/', '-')}-fr-xml.xml"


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
        return filestore_xml_url(self.eli)


@dataclass(frozen=True)
class BaseLaw:
    """A base text housing dossiers amend, ingested in its current version (#140)."""
    key: str  # doc key: `consolidated_law/<key>`
    eli: str  # the work, e.g. `eli/etat/leg/loi/2006/09/21/n1`
    title: str
    heading_filter: str | None = None  # keep only articles under this heading (Code civil)


# From docs/research/legilux-consolidated-laws.md, table 1: the base texts housing dossiers
# 8000+ amend. The 2022 subvention de loyer law is left out: repealed by a554.
HOUSING_BASE_LAWS = (
    BaseLaw("code-civil", "eli/etat/leg/loi/1804/03/21/n1",
            "Code civil, titre VIII : Du contrat de louage", "Du contrat de louage"),
    BaseLaw("loi-2006-09-21-bail", "eli/etat/leg/loi/2006/09/21/n1",
            "Loi modifiée du 21 septembre 2006 sur le bail à usage d'habitation"),
    BaseLaw("loi-2023-08-07-logement-abordable", "eli/etat/leg/loi/2023/08/07/a611",
            "Loi modifiée du 7 août 2023 relative au logement abordable"),
    BaseLaw("loi-2023-08-07-aides-logement", "eli/etat/leg/loi/2023/08/07/a554",
            "Loi modifiée du 7 août 2023 relative aux aides individuelles au logement"),
    BaseLaw("loi-2017-04-24-fonds-du-logement", "eli/etat/leg/loi/2017/04/24/a479",
            "Loi modifiée du 24 avril 2017 portant réorganisation de l'établissement public "
            "nommé « Fonds du Logement »"),
    BaseLaw("loi-1979-02-25-aide-au-logement", "eli/etat/leg/loi/1979/02/25/n3",
            "Loi modifiée du 25 février 1979 concernant l'aide au logement"),
    BaseLaw("loi-2020-03-25-fonds-special-logement", "eli/etat/leg/loi/2020/03/25/a188",
            "Loi modifiée du 25 mars 2020 relative au Fonds spécial de soutien au "
            "développement du logement"),
    BaseLaw("loi-2021-07-30-pacte-logement", "eli/etat/leg/loi/2021/07/30/a624",
            "Loi modifiée du 30 juillet 2021 relative au Pacte logement 2.0"),
    BaseLaw("loi-2008-10-22-promotion-habitat", "eli/etat/leg/loi/2008/10/22/n1",
            "Loi modifiée du 22 octobre 2008 portant promotion de l'habitat et création "
            "d'un pacte logement avec les communes"),
    BaseLaw("loi-2024-05-22-relance-logement", "eli/etat/leg/loi/2024/05/22/a219",
            "Loi modifiée du 22 mai 2024 relative à la relance du marché du logement"),
    BaseLaw("loi-2002-07-30-fiscalite-immobiliere", "eli/etat/leg/loi/2002/07/30/n1",
            "Loi modifiée du 30 juillet 2002 déterminant différentes mesures fiscales "
            "destinées à encourager la mise sur le marché de terrains à bâtir et "
            "d'immeubles d'habitation"),
    BaseLaw("loi-2004-07-19-amenagement-communal", "eli/etat/leg/loi/2004/07/19/n1",
            "Loi modifiée du 19 juillet 2004 concernant l'aménagement communal et le "
            "développement urbain"),
    BaseLaw("loi-2016-12-23-aides-durabilite", "eli/etat/leg/loi/2016/12/23/n20",
            "Loi modifiée du 23 décembre 2016 instituant un régime d'aides pour la promotion "
            "de la durabilité, de l'utilisation rationnelle de l'énergie et des énergies "
            "renouvelables dans le domaine du logement"),
    BaseLaw("loi-2026-07-24-aides-durabilite", "eli/etat/leg/loi/2026/07/24/a416",
            "Loi du 24 juillet 2026 relative aux aides pour la durabilité dans le domaine "
            "du logement"),
)


@dataclass(frozen=True)
class ConsolidatedLaw:
    """The current version of a base law: its applicable consolidation, else its original."""
    base: BaseLaw
    eli: str  # `…/n1/consolide/20261002`, `…/code/civil/20261201`, or `…/a416/jo`
    applicable_from: date | None  # None for an original never amended

    @property
    def xml_url(self) -> str:
        return filestore_xml_url(self.eli)


def fetch_current_versions(bases: tuple[BaseLaw, ...]) -> list[ConsolidatedLaw]:
    """
    The current version of each base law, in the order given.

    Purpose: `consolidated_law_pipeline`; a new ELI means a new version to ingest.
    """
    values = " ".join(f"<{DATA_HOST}{base.eli}>" for base in bases)
    query = _CURRENT_VERSIONS_QUERY.format(bases=values, applicable=_APPLICABLE)
    response = requests.post(SPARQL_URL, data={"query": query},
                             headers={**HEADERS, "Accept": "text/csv"}, timeout=TIMEOUT_S)
    response.raise_for_status()
    rows = {row["base"].removeprefix(DATA_HOST): row
            for row in csv.DictReader(io.StringIO(response.text))}
    versions = []
    for base in bases:
        row = rows.get(base.eli, {})
        current = (row.get("current") or "").removeprefix(DATA_HOST)
        versions.append(ConsolidatedLaw(base=base, eli=current or f"{base.eli}/jo",
                                        applicable_from=_parse_date(row.get("applicableFrom")
                                                                    or "")))
    return versions


def fetch_cached_xml(url: str, cache_dir: Path) -> bytes:
    """
    The file at `url`, from `cache_dir` if fetched before, else downloaded (then a 1 s pause).

    Purpose: a version's file never changes under its ELI, so it is fetched once (#140).
    """
    path = cache_dir / url.rsplit("/", 1)[-1]
    if path.exists():
        return path.read_bytes()
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT_S)
    response.raise_for_status()
    cache_dir.mkdir(parents=True, exist_ok=True)
    path.write_bytes(response.content)
    time.sleep(FETCH_DELAY_S)
    return response.content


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
