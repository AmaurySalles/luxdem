"""
The law a dossier became, as published in the Journal officiel (#112): from Legilux SPARQL.
"""
from datetime import date

from sqlmodel import Field
from sqlmodel import SQLModel


class DossierLaw(SQLModel, table=True):
    """
    One row per enacted dossier: its law's ELI and dates. Replaced on each Legilux run.

    NOTE: dossiers voted but not yet published have no row; the law's chunks are in Chroma as
    `doc_type: law`, keyed by the same dossier number.
    """
    __tablename__ = "dossier_law"

    dossier_id: int = Field(foreign_key="dossier.id", primary_key=True)
    eli: str  # e.g. `eli/etat/leg/loi/2026/09/07/a476/jo`
    title: str
    date_document: date | None = Field(default=None)
    publication_date: date | None = Field(default=None)
    entry_into_force: date | None = Field(default=None)
