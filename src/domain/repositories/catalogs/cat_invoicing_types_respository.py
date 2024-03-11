from sqlalchemy import select, Table, MetaData
from sqlalchemy.orm import aliased
from ..base_repository import BaseRepository
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus

from sqlalchemy import select, Table, MetaData, join, or_
from sqlalchemy.orm import aliased


class CatInvoiceTypesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)
        self.metadata = MetaData()

    def search_invoice_types_with_status(self, search_query):
        stmt = (
            select(
                CatInvoicingTypes.cat_invoice_type_id,
                CatInvoicingTypes.name,
                CatInvoicingTypes.short_name,
                CatInvoicingTypes.long_name,
                CatInvoicingTypes.created_by,
                CatInvoicingTypes.created_at,
                CatInvoicingTypes.updated_by,
                CatInvoicingTypes.updated_at,
                CatStatus.name.label("object_status_id"),
            )
            .join(
                ObjectStatus,
                CatInvoicingTypes.object_status_id == ObjectStatus.object_status_id,
            )
            .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
            .select_from(CatInvoicingTypes)
        )

        if search_query:
            search_conditions = (
                CatInvoicingTypes.short_name.ilike(f"%{search_query}%")
                | CatInvoicingTypes.long_name.ilike(f"%{search_query}%")
                | CatInvoicingTypes.name.ilike(f"%{search_query}%")
            )
            stmt = stmt.where(search_conditions)

        results = self.session.execute(stmt).fetchall()
        return results
