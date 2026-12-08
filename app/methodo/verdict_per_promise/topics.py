"""The coalition agreement as Topics: its chunks grouped by sub-section, in reading order."""
from dataclasses import dataclass

from langchain_chroma import Chroma

from app.methodo.evidence import DocType
from app.methodo.evidence import Passage
from app.methodo.evidence import to_passage


@dataclass(frozen=True)
class TopicSource:
    """One sub-section of the agreement with the text Statements are extracted from."""
    chapter: str
    heading_path: str
    position: int  # chunk index of its first passage
    passages: list[Passage]


def load_topic_sources(vectorstore: Chroma, chapters: list[str] | None = None) -> list[TopicSource]:
    """
    Topics of the given chapters (default: the whole agreement), in reading order.

    Purpose: input of `pipeline.statement_extraction_pipeline`.

    NOTE: a chunk with no chapter (the agreement's preamble) belongs to no Topic and is
    left out. A chapter's text before its first sub-header is a Topic named after the chapter.
    """
    result = vectorstore.get(where={"doc_type": DocType.COALITION.value})
    chunks = sorted(zip(result["documents"], result["metadatas"]),
                    key=lambda chunk: chunk[1]["chunk_index"])
    topics: dict[str, TopicSource] = {}
    for text, metadata in chunks:
        chapter, heading_path = metadata.get("header"), metadata.get("heading_path")
        if not chapter or not heading_path or (chapters is not None and chapter not in chapters):
            continue
        topic = topics.setdefault(heading_path, TopicSource(
            chapter=chapter, heading_path=heading_path, position=metadata["chunk_index"],
            passages=[]))
        topic.passages.append(to_passage(text, metadata))
    return list(topics.values())
