from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.strategies.query_strategy import QueryStrategy


class CatTaxesStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            CatTaxes,
            model.cat_tax_id == CatTaxes.cat_tax_id,
            is_outer=True,
        )
        return query_builder
