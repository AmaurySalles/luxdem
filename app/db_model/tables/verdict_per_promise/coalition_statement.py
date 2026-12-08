"""
What the per-promise verdict judges: the coalition agreement cut into Topics (its
sub-sections) and each Topic into Statements, scored for how binding and how checkable
they are.
"""
from sqlmodel import Field
from sqlmodel import SQLModel

from app.domain_model import Instrument


class CoalitionTopic(SQLModel, table=True):
    """
    One sub-section of the coalition agreement, e.g. 'Logement > Location-vente'.

    NOTE: keyed by heading path, not by chunk: a sub-section over the chunk size is several
    chunks but one Topic. It has no verdict of its own; it shows its Statements' verdicts.
    """
    __tablename__ = "coalition_topic"

    id: int | None = Field(default=None, primary_key=True)
    chapter: str = Field(index=True)
    heading_path: str = Field(unique=True, index=True)
    position: int  # reading order in the agreement (its first chunk's index)


class CoalitionStatement(SQLModel, table=True):
    """
    One atomic statement extracted from a Topic by the chat model.

    NOTE: `engagement` and `verifiability` are the model's raw scores. Min-max normalisation
    over all stored statements is computed on read (`normalised_engagement`), never stored:
    extracting another chapter must not rewrite these.
    """
    __tablename__ = "coalition_statement"

    id: int | None = Field(default=None, primary_key=True)
    topic_id: int = Field(foreign_key="coalition_topic.id", index=True)
    position: int  # order within the Topic
    text: str  # self-contained wording, readable without the rest of the Topic
    quote: str  # the sentence of the agreement it comes from
    passage_id: str  # 'coalition#120': the chunk holding the quote
    quote_verified: bool  # False: the quote was not found verbatim in that chunk
    engagement: float  # 0 = context, no action; 1 = concrete promise to implement
    verifiability: float  # 0 = vague; 1 = precise, numbered, named or otherwise checkable
    instrument: Instrument | None = None  # None: the model gave none of the known ones
    instrument_detail: str = ""  # what the instrument is, when it is Instrument.Other
    model_used: str
