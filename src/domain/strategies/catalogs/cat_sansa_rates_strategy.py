from domain.strategies.catalogs.object_status_join_strategy import (
    CombinedStatusJoinStrategy,
)
from domain.strategies.query_strategy import QueryStrategy


class CatSansaRatesStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")

        query_builder = CombinedStatusJoinStrategy().apply(query_builder, model)

        return query_builder
