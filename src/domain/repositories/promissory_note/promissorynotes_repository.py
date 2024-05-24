import logging
from result import Err
from sqlalchemy import func
from sqlmodel import select

from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.contracts.contracts import Contract
from domain.entities.credit.credit import CreditNoteInvoice
from domain.entities.customers.customers import Customers
from domain.entities.filter import FilterPromissoryNote
from domain.entities.invoice.contract_invoice import ContractInvoice
from domain.entities.invoice.invoices import Invoices
from domain.entities.models import PaymentInvoice
from domain.entities.promissory_note.invoice_promissory_note import (
    InvoicePromissoryNote,
)
from domain.entities.promissory_note.promissory_notes import PromissoryNote

from domain.utils.data_sanitization_utils import formattedStartEndDate

logger = logging.getLogger(__name__)


class PromissoryNoteRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def promissory_note_add(self, payment):
        self.session_manager.session.add(payment)

    def promissory_note_list(self, _filterPromissory_note: FilterPromissoryNote):
        try:
            amount_related_promissory_note = (
                select(
                    InvoicePromissoryNote.promissory_note_id,
                    func.sum(InvoicePromissoryNote.related_amount).label(
                        "related_amount"
                    ),
                )
                .group_by(
                    InvoicePromissoryNote.promissory_note_id,
                    InvoicePromissoryNote.contract_id,
                )
                .subquery()
            )

            query = (
                select(
                    PromissoryNote.promissory_note_id,
                    PromissoryNote.consecutive,
                    PromissoryNote.amount,
                    amount_related_promissory_note.c.related_amount,
                    (
                        PromissoryNote.amount
                        - amount_related_promissory_note.c.related_amount
                    ).label("balance"),
                    Customers.customer_id,
                    Customers.short_name,
                    Contract.contract_id,
                    Contract.short_name,
                    PromissoryNote.settled,
                    PromissoryNote.tax_amount,
                    PromissoryNote.tax_id,
                )
                .select_from(PromissoryNote, Customers, Contract)
                .join(
                    amount_related_promissory_note,
                    PromissoryNote.promissory_note_id
                    == amount_related_promissory_note.c.promissory_note_id,
                )
                .join(Contract, Contract.contract_id == PromissoryNote.contract_id)
                .join(Customers, Customers.customer_id == Contract.customer_id)
            )

            if _filterPromissory_note.company_id:
                query = query.where(
                    Contract.company_id == _filterPromissory_note.company_id
                )

            if _filterPromissory_note.customer_id:
                query = query.where(
                    Contract.customer_id == _filterPromissory_note.customer_id
                )

            if _filterPromissory_note.date_init:
                date_init = formattedStartEndDate(_filterPromissory_note.date_init)
                query = query.where(PromissoryNote.record_date >= date_init)

            if _filterPromissory_note.date_end:
                date_end = formattedStartEndDate("", _filterPromissory_note.date_end)
                query = query.where(PromissoryNote.record_date <= date_end)

            if _filterPromissory_note.year:
                query = query.where(Contract.year == _filterPromissory_note.year)

            logger.info(f"Query: {query}")
            response = self.session_manager.session.exec(query).all()
            logger.info(f"Response: {response}")
            return response
        except Exception as e:
            logger.error(f"action_response: {e}")
            return f"Unexpected error: {str(e)}"

    def promissory_note_related(self, _filterPromissory_note):
        try:
            amount_related_promissory_note = (
                select(
                    InvoicePromissoryNote.promissory_note_id,
                    func.sum(InvoicePromissoryNote.related_amount).label(
                        "related_amount"
                    ),
                )
                .group_by(
                    InvoicePromissoryNote.promissory_note_id,
                    InvoicePromissoryNote.contract_id,
                )
                .subquery()
            )

            query = (
                select(
                    PromissoryNote.promissory_note_id,
                    PromissoryNote.consecutive,
                    PromissoryNote.amount,
                    amount_related_promissory_note.c.related_amount,
                    Customers.customer_id,
                    Customers.short_name,
                    Contract.contract_id,
                    Contract.short_name,
                )
                .select_from(PromissoryNote, Customers, Contract)
                .join(
                    amount_related_promissory_note,
                    PromissoryNote.promissory_note_id
                    == amount_related_promissory_note.c.promissory_note_id,
                )
                .join(Contract, Contract.contract_id == PromissoryNote.contract_id)
                .join(Customers, Customers.customer_id == Contract.customer_id)
            )
            response = self.session_manager.session.exec(query).all()
            return response
        except Exception as e:
            logger.error(f"action_response: {e}")
            return f"Unexpected error: {str(e)}"

    def promissory_note_invoice(self, _filterPromissory_note):
        try:
            amount_related_credit_note = (
                select(
                    CreditNoteInvoice.invoice_id,
                    func.sum(CreditNoteInvoice.subtotal_related).label(
                        "related_amount_credit_note"
                    ),
                )
                .group_by(CreditNoteInvoice.invoice_id)
                .subquery()
            )

            amount_related_payment = (
                select(
                    PaymentInvoice.invoice_id,
                    func.sum(PaymentInvoice.amount_related).label(
                        "related_amount_payment"
                    ),
                )
                .group_by(PaymentInvoice.invoice_id)
                .subquery()
            )
            query = (
                select(
                    Invoices.invoice_id,
                    Invoices.folio,
                    Invoices.forma_pago,
                    Invoices.date_create,
                    CatMonedaSat.short_name,
                    CatInvoicingTypes.name,
                    Invoices.subtotal,
                    Invoices.total,
                    amount_related_credit_note.c.related_amount_credit_note,
                    amount_related_payment.c.related_amount_payment,
                )
                .select_from(Invoices, Customers, Contract, ContractInvoice)
                .join(
                    amount_related_credit_note,
                    Invoices.invoice_id == amount_related_credit_note.c.invoice_id,
                )
                .join(
                    amount_related_payment,
                    Invoices.invoice_id == amount_related_payment.c.invoice_id,
                )
                .join(Contract, Contract.contract_id == PromissoryNote.contract_id)
                .join(Customers, Customers.customer_id == Contract.customer_id)
                .join(
                    ContractInvoice,
                    ContractInvoice.invoice_id == Invoices.invoice_id
                    and ContractInvoice.contract_id == Contract.contract_id,
                )
            )
            response = self.session_manager.session.exec(query).all()
            return response
        except Exception as e:
            logger.error(f"action_response: {e}")
            return f"Unexpected error: {str(e)}"
