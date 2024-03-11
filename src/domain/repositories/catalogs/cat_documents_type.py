from sqlalchemy import select, Table, MetaData
from sqlalchemy.orm import aliased
from ..base_repository import BaseRepository
from domain.entities.catalogs.cat_documents_type import CatDocumentsType
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus

from sqlalchemy import select, Table, MetaData, join, or_


class CatDocumentsTypeRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)
        self.metadata = MetaData()

    def search_with_status(self, search_query):
        stmt = (
            select(
                CatDocumentsType.cat_document_type_id,
                CatDocumentsType.name,
                CatDocumentsType.short_name,
                CatDocumentsType.long_name,
                CatDocumentsType.created_by,
                CatDocumentsType.created_at,
                CatDocumentsType.updated_by,
                CatDocumentsType.updated_at,
                CatStatus.name.label("object_status_id"),
            )
            .join(
                ObjectStatus,
                CatDocumentsType.object_status_id == ObjectStatus.object_status_id,
            )
            .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
            .select_from(CatDocumentsType)
        )

        if search_query:
            search_conditions = (
                CatDocumentsType.short_name.ilike(f"%{search_query}%")
                | CatDocumentsType.long_name.ilike(f"%{search_query}%")
                | CatStatus.name.ilike(f"%{search_query}%")
            )
            stmt = stmt.where(search_conditions)

        results = self.session.execute(stmt).fetchall()
        return results
