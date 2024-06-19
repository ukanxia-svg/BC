from domain.entities.credit.credit import CreditNoteInvoice
from domain.entities.invoice.invoices import Invoices
from domain.strategies.query_strategy import QueryStrategy

from domain.strategies.query_strategy import QueryStrategy


class CreditNoteInvoicesStrategy(QueryStrategy):
    def apply(self, query_builder, model):

        query_builder.add_join(
            CreditNoteInvoice,
            Invoices.invoice_id == CreditNoteInvoice.invoice_id,
            is_outer=True,
        )
        return query_builder
