from domain.strategies.query_strategy import QueryStrategy

from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.strategies.query_strategy import QueryStrategy


class CombinedStatusJoinStrategy(QueryStrategy):
    def apply(self, query_builder, model):
        query_builder.add_join(
            ObjectStatus,
            model.object_status_id == ObjectStatus.object_status_id,
            is_outer=True,
        )
        query_builder.add_join(
            CatStatus,
            ObjectStatus.cat_status_id == CatStatus.cat_status_id,
            is_outer=True,
        )
        return query_builder
