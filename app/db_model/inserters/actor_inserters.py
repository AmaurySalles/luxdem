"""
Write operations for the actor registry (#90). Actors and aliases are only ever added;
affiliations, document issuers and dossier roles are replaced as a whole.
"""
from sqlmodel import delete
from sqlmodel import Session

from app.db_model.tables.actor import Actor
from app.db_model.tables.actor import ActorAlias
from app.db_model.tables.actor import Affiliation
from app.db_model.tables.actor import DocumentIssuer
from app.db_model.tables.actor import DossierRole
from app.domain_model.actor import ActorKind


def create_actor(session: Session, kind: ActorKind, name: str, alias: str, *,
                 chd_deputy_id: int | None = None, is_unresolved: bool = False) -> Actor:
    """A new actor with its first alias, flushed so it has an id."""
    actor = Actor(kind=kind, canonical_name=name, chd_deputy_id=chd_deputy_id,
                  is_unresolved=is_unresolved)
    session.add(actor)
    session.flush()
    session.add(ActorAlias(alias=alias, actor_id=actor.id))
    return actor


def add_actor_alias(session: Session, alias: str, actor_id: int) -> None:
    session.add(ActorAlias(alias=alias, actor_id=actor_id))


def set_actor_chd_deputy_id(session: Session, actor: Actor, chd_deputy_id: int) -> None:
    """Key a person found by name on their chd.lu id; they are no longer unresolved."""
    actor.chd_deputy_id = chd_deputy_id
    actor.is_unresolved = False
    session.add(actor)


def mark_actor_resolved(session: Session, actor: Actor) -> None:
    actor.is_unresolved = False
    session.add(actor)


def replace_actor_facts(session: Session, affiliations: list[Affiliation],
                        issuers: list[DocumentIssuer], roles: list[DossierRole]) -> None:
    """Replace all affiliations, document issuers and dossier roles, and commit the actors."""
    session.exec(delete(Affiliation))
    session.exec(delete(DocumentIssuer))
    session.exec(delete(DossierRole))
    session.add_all([*affiliations, *issuers, *roles])
    session.commit()
