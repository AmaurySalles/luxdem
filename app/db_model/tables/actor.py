"""
Actors and their dated affiliations (#90, roster from #93), and the facts about them that need
no model: who issued each CHD document and who authored or reported each dossier.

Actors are never deleted: fact rows extracted later (#90) reference their ids. Aliases,
affiliations, issuers and roles are rebuilt by `build-actors-command`.
"""
from datetime import date

from sqlmodel import Field
from sqlmodel import SQLModel

from app.domain_model.actor import ActorKind
from app.domain_model.actor import DossierRoleKind


class Actor(SQLModel, table=True):
    """
    One person, party, government, ministry, committee or body.

    NOTE: a person is keyed on their chd.lu deputy id when known (`/fr/deputy/{id}`, #93),
    else found by name; `is_unresolved` marks a name no roster source knows, for review.
    """
    __tablename__ = "actor"

    id: int | None = Field(default=None, primary_key=True)
    kind: ActorKind = Field(index=True)
    canonical_name: str
    chd_deputy_id: int | None = Field(default=None, unique=True)
    is_unresolved: bool = False


class ActorAlias(SQLModel, table=True):
    """A normalised name form (`normalize_alias`) that resolves to one actor."""
    __tablename__ = "actor_alias"

    alias: str = Field(primary_key=True)
    actor_id: int = Field(foreign_key="actor.id", index=True)


class Affiliation(SQLModel, table=True):
    """
    A member actor in a group actor over a period: person → party, committee or ministry,
    party → government.
    """
    __tablename__ = "affiliation"

    id: int | None = Field(default=None, primary_key=True)
    member_id: int = Field(foreign_key="actor.id", index=True)
    group_id: int = Field(foreign_key="actor.id", index=True)
    role: str | None = None  # 'Président', 'Membre' for committees
    valid_from: date | None = None  # None: the source gives no date
    valid_to: date | None = None  # None: ongoing, or no date given
    source: str


class DocumentIssuer(SQLModel, table=True):
    """Who issued a CHD document (avis, amendment, prise de position), read from its title."""
    __tablename__ = "document_issuer"

    dossier_id: int = Field(foreign_key="dossier.id", primary_key=True)
    url: str = Field(primary_key=True)
    actor_id: int = Field(foreign_key="actor.id", primary_key=True, index=True)


class DossierRole(SQLModel, table=True):
    """A dossier's author or rapporteur, from its chd.lu page."""
    __tablename__ = "dossier_role"

    dossier_id: int = Field(foreign_key="dossier.id", primary_key=True)
    actor_id: int = Field(foreign_key="actor.id", primary_key=True, index=True)
    role: DossierRoleKind = Field(primary_key=True)
