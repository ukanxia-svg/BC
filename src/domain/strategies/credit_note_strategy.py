from domain.entities.credit.credit import CreditNote
from domain.strategies.query_strategy import QueryStrategy

class CreditNoteStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            CreditNote,
            model.credit_note_id == CreditNote.credit_note_id,
            is_outer=True,
        )
        return query_builder