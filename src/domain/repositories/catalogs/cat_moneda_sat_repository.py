from sqlalchemy import select, or_
from sqlalchemy import MetaData

from sqlalchemy.orm import aliased
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.repositories.base_repository import BaseRepository


class CatMonedaSatRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)
        self.metadata = MetaData()

    def search_moneda_sat(self, search_query):
        cit = aliased(CatMonedaSat)
        os = aliased(ObjectStatus)
        cs = aliased(CatStatus)

        stmt = (
            select(
                cit.object_status_id,
                cit.c_moneda,
                cit.name,
                cit.short_name,
                cit.long_name,
                cit.created_by,
                cit.created_at,
                cit.updated_by,
                cit.updated_at,
                cs.name.label("object_status_id"),
            )
            .join(os, cit.object_status_id == os.object_status_id)
            .join(cs, os.cat_status_id == cs.cat_status_id)
            .where(
                or_(
                    cit.short_name.ilike(search_query),
                    cit.long_name.ilike(search_query),
                    cit.name.ilike(search_query),
                )
            )
        )

        # Executing the query
        results = self.session.execute(stmt).fetchall()
        return results
