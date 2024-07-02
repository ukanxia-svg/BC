from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.strategies.query_strategy import QueryStrategy


class ElectronicPostmarkStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            ElectronicPostmark,
            model.invoice_id == ElectronicPostmark.cfdi_id,
            is_outer=True,
        )
        return query_builder
