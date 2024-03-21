from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.strategies.catalogs.object_status_join_strategy import (
    CombinedStatusJoinStrategy,
)
from domain.strategies.query_strategy import QueryStrategy


class CatInvoiceSubTypesStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")

        query_builder = CombinedStatusJoinStrategy().apply(query_builder, model)

        query_builder.add_join(
            CatInvoicingTypes,
            model.cat_invoice_type_id == CatInvoicingTypes.cat_invoice_type_id,
            is_outer=True,
        )
        return query_builder
