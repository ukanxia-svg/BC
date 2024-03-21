from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.strategies.catalogs.cat_invoice_sub_types_strategy import (
    CatInvoiceSubTypesStrategy,
)
from domain.utils.query_builder import QueryBuilder
from ..base_repository import BaseRepository


class CatInvoiceSubTypesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)

    def perform_search(self, search_query):
        builder = QueryBuilder(self.model)
        builder.reset_query()

        strategy = CatInvoiceSubTypesStrategy()
        strategy.apply(builder, self.model)

        if search_query:
            condition = (
                CatInvoiceSubTypes.name.ilike(f"%{search_query}%")
                | CatInvoiceSubTypes.long_name.ilike(f"%{search_query}%")
                | CatInvoiceSubTypes.short_name.ilike(f"%{search_query}%")
                | CatInvoicingTypes.name.ilike(f"%{search_query}%")
                | CatStatus.name.ilike(f"%{search_query}%")
            )
            builder.add_condition(condition)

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
