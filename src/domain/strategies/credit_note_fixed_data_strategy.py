from domain.entities.credit.credit import CreditNoteFixedData, CreditNoteInvoice
from domain.strategies.query_strategy import QueryStrategy


class CreditNoteFixedDataStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            CreditNoteFixedData,
            model.credit_note_id == CreditNoteFixedData.credit_note_id,
            is_outer=True,
        )
        return query_builder
