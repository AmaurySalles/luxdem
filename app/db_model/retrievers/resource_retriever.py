from sqlmodel import col
from sqlmodel import Session, select
from app.db_model.tables import Dossier
from app.db_model.tables import Resource


def retrieve_all_resources(session: Session, 
                          title: str | None = None,
                          limit: int | None = None,
                          dossier_numbers: list[str] | None = None,
                          ) -> list[Resource]:
    """
    Retrieve all resources by title, optionally of the given dossiers only.
    If title is not provided, retrieve all resources.
    """
    query = select(Resource)
    if title:
        query = query.where(Resource.title == title)
    if dossier_numbers:
        query = query.join(Dossier).where(col(Dossier.number).in_(dossier_numbers))
    if limit:
        query = query.limit(limit)

    return session.exec(query).all()
    
    