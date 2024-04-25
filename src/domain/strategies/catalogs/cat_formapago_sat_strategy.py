from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.strategies.query_strategy import QueryStrategy


class CatFormaPagoSATStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            CatFormaPagoSat,
            model.cat_formapago_sat_id == CatFormaPagoSat.cat_formapago_sat_id,
            is_outer=True,
        )
        return query_builder
