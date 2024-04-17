from domain.entities.catalogs.cat_type_tax import CatTypeTax
from domain.strategies.catalogs.object_status_join_strategy import (
    CombinedStatusJoinStrategy,
)
from domain.strategies.query_strategy import QueryStrategy


class CatTypeTaxeStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")

        query_builder = CombinedStatusJoinStrategy().apply(query_builder, model)

        query_builder.add_join(
            CatTypeTax,
            model.cat_type_tax_id == CatTypeTax.cat_type_tax_id,
            is_outer=True,
        )
        return query_builder
