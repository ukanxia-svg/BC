from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.strategies.query_strategy import QueryStrategy


class CatTaxStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            CatTaxes,
            model.iva_cat_taxes_id == CatTaxes.cat_tax_id,
            is_outer=True,
        )
        return query_builder
