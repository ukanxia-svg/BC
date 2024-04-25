from domain.entities.catalogs.cat_series import CatSeries
from domain.strategies.query_strategy import QueryStrategy


class CatSeriesStratergy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            CatSeries,
            model.cat_serie_id == CatSeries.cat_serie_id,
            is_outer=True,
        )
        return query_builder
