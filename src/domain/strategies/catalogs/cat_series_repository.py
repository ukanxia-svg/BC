from domain.strategies.query_strategy import QueryStrategy


class CatSeriesStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")

        return query_builder
