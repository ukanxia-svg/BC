from domain.entities.invoice.invoices import Invoices
from domain.strategies.query_strategy import QueryStrategy

class FixedDataStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            Invoices,
            model.invoice_id == Invoices.invoice_id,
            is_outer=True,
        )
        return query_builder