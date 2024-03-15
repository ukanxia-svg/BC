from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.utils.query_builder import QueryBuilder
from ..base_repository import BaseRepository


class CatInvoiceSubTypesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)

    def add_joins(self, builder):
        builder.add_join(
            ObjectStatus,
            CatInvoiceSubTypes.object_status_id == ObjectStatus.object_status_id,
            is_outer=True,
        )
        builder.add_join(
            CatStatus,
            ObjectStatus.cat_status_id == CatStatus.cat_status_id,
            is_outer=True,
        )
        builder.add_join(
            CatInvoicingTypes,
            CatInvoiceSubTypes.cat_invoice_type_id
            == CatInvoicingTypes.cat_invoice_type_id,
            is_outer=True,
        )  # Asegúrate de que esta relación sea correcta.

    def add_conditions(self, builder, search_query):
        if search_query:
            condition = (
                CatInvoiceSubTypes.name.ilike(f"%{search_query}%")
                | CatInvoiceSubTypes.long_name.ilike(f"%{search_query}%")
                | CatInvoiceSubTypes.short_name.ilike(f"%{search_query}%")
                | CatInvoicingTypes.name.ilike(f"%{search_query}%")
                | CatStatus.name.ilike(f"%{search_query}%")
            )
            builder.add_condition(condition)

    def perform_search(self, search_query):
        builder = QueryBuilder(CatInvoiceSubTypes)
        self.add_joins(builder)
        self.add_conditions(builder, search_query)

        builder.add_select_columns(
            CatInvoiceSubTypes.cat_invoice_subcategory_id,
            CatInvoiceSubTypes.name,
            CatInvoiceSubTypes.short_name,
            CatInvoiceSubTypes.long_name,
            CatInvoicingTypes.name.label("cat_invoice_type_id"),
            CatStatus.name.label("object_status_id"),
            CatInvoiceSubTypes.created_by,
            CatInvoiceSubTypes.created_at,
            CatInvoiceSubTypes.updated_by,
            CatInvoiceSubTypes.updated_at,
        )

        query = builder.build()
        results = self.session.execute(query).mappings().all()
        return results
