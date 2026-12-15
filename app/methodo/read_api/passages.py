"""Cited passages in the read API's one `Passage` shape, with their document's title and link."""
from langchain_chroma import Chroma
from sqlmodel import Session

from app.domain_model.read_api import Passage
from app.methodo.evidence import DocType
from app.methodo.evidence import Passage as EvidencePassage
from app.methodo.passage_sources import source_documents

# The contract knows 5 kinds; CHD documents of a dossier (avis, amendments, reports) are
# `dossier` for it
_KINDS = {DocType.COALITION: "coalition", DocType.ONH: "onh", DocType.LAW: "law",
          DocType.CONSOLIDATED_LAW: "consolidated_law"}


def read_api_passages(session: Session, vectorstore: Chroma, passages: list[EvidencePassage],
                      coalition_url: str | None) -> list[Passage]:
    """
    `passages` with their document's title and official link, in the given order.

    NOTE: chunks store no page number, so `page` is null; a source with no known link gets
    an empty `official_url` (the contract wants a string).
    """
    sources = source_documents(session, vectorstore, [p.id for p in passages], coalition_url)
    shaped = []
    for passage in passages:
        key = passage.id.split("#")[0]
        source = sources[key]
        shaped.append(Passage(id=passage.id,
                              kind=_KINDS.get(DocType(key.split("/")[0]), "dossier"),
                              document_title=source.title, official_url=source.url or "",
                              page=None, quote=passage.text))
    return shaped
