from domain.entities.customers.customers import Customers
from domain.strategies.query_strategy import QueryStrategy


class CustomerStrategy(QueryStrategy):
    def apply(self, query_builder, model=None, outer=True):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            Customers,
            model.customer_id == Customers.customer_id,
            is_outer=outer,
        )
        return query_builder
