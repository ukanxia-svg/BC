from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.strategies.query_strategy import QueryStrategy


class CatMonedaCreditNotesSATStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            CatMonedaSat,
            model.moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
            is_outer=True,
        )
        return query_builder
