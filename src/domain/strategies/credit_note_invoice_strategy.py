from domain.entities.credit.credit import CreditNoteInvoice
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.invoices import Invoices
from domain.strategies.query_strategy import QueryStrategy


class CreditNoteInvoiceStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            CreditNoteInvoice,
            model.credit_note_id == CreditNoteInvoice.credit_note_id,
            is_outer=True,
        )
        query_builder.add_join(
            CreditNoteInvoice,
            CreditNoteInvoice.invoice_id == Invoices.invoice_id,
            is_outer=True,
        )
        query_builder.add_join(
            ElectronicPostmark,
            Invoices.invoice_id == ElectronicPostmark.cfdi_id,
            is_outer=True,
        )
        return query_builder
