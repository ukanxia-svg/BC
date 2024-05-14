from sqlalchemy import func
from sqlmodel import select

from domain.entities.contracts.contracts import Contract
from domain.entities.customers.customers import Customers
from domain.entities.promissory_note.invoice_promissory_note import (
    InvoicePromissoryNote,
)
from domain.entities.promissory_note.promissory_notes import PromissoryNote
from domain.strategies.catalogs.object_status_join_strategy import (
    CombinedStatusJoinStrategy,
)


class PromissoryNoteRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def promissory_note_add(self, payment):
        self.session_manager.session.add(payment)

    def promissory_note_list(self, _filterPromissory_note):

        amount_related_promissory_note = (
            select(
                InvoicePromissoryNote.promissory_note_id,
                func.sum(InvoicePromissoryNote.related_amount),
            )
            .group_by(
                InvoicePromissoryNote.promissory_note_id,
                InvoicePromissoryNote.contract_id,
            )
            .subquery()
        )

        query = select(
            PromissoryNote.promissory_note_id,
            PromissoryNote.consecutive,
            PromissoryNote.amount,
            amount_related_promissory_note.c.related_amount,
            Customers.customer_id,
            Customers.short_name,
            Contract.contract_id,
            Contract.short_name,
        )

        query = CombinedStatusJoinStrategy.apply(query, PromissoryNote)

        print(query)
        raise ()
        response = self.session_manager.session.exec(query)
        return response.all()
