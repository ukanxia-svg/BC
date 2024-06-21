import logging
from result import Err
from sqlalchemy import func
from sqlmodel import select
from datetime import datetime

from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.contracts.contracts import Contract
from domain.entities.credit.credit import CreditNoteInvoice
from domain.entities.customers.customers import Customers
from domain.entities.filter import FilterPromissoryNote
from domain.entities.invoice.contract_invoice import ContractInvoice
from domain.entities.invoice.invoices import Invoices
from domain.entities.models import PaymentInvoice
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.entities.promissory_note.invoice_promissory_note import (
    InvoicePromissoryNote,
)
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.promissory_note.promissory_notes import PromissoryNote

from domain.utils.data_sanitization_utils import formattedStartEndDate

logger = logging.getLogger(__name__)


class PromissoryNoteRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def promissory_note_add(self, promissory_note):
        self.session_manager.session.add(promissory_note)

    def promissory_note_list(self, _filterPromissory_note: FilterPromissoryNote):
        try:
            amount_related_promissory_note = (
                select(
                    InvoicePromissoryNote.promissory_note_id,
                    func.sum(InvoicePromissoryNote.related_amount).label("related_amount"),
                )
                .group_by(InvoicePromissoryNote.promissory_note_id)
                .subquery()
            )

            query = (
                select(
                    PromissoryNote.promissory_note_id,
                    PromissoryNote.consecutive,
                    PromissoryNote.amount,
                    amount_related_promissory_note.c.related_amount,
                    (PromissoryNote.amount - amount_related_promissory_note.c.related_amount).label("balance"),
                    Customers.customer_id,
                    Customers.short_name.label("customer_short_name"),
                    Contract.contract_id,
                    Contract.short_name.label("contract_short_name"),
                    PromissoryNote.settled,
                    PromissoryNote.tax_amount,
                    PromissoryNote.tax_id,
                    CatTaxes.tax_percentage,
                    ObjectStatus.object_status_id,
                    CatStatus.name.label("status_name")
                )
                .join(amount_related_promissory_note, PromissoryNote.promissory_note_id == amount_related_promissory_note.c.promissory_note_id, isouter=True)
                .join(Contract, Contract.contract_id == PromissoryNote.contract_id)
                .join(Customers, Customers.customer_id == Contract.customer_id)
                .join(CatTaxes, CatTaxes.cat_tax_id == PromissoryNote.tax_id, isouter=True)
                .join(ObjectStatus, ObjectStatus.object_status_id == PromissoryNote.object_status_id)
                .join(CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id)
            )

            if _filterPromissory_note.company_id:
                query = query.where(Contract.company_id == _filterPromissory_note.company_id)
            if _filterPromissory_note.customer_id:
                query = query.where(Customers.customer_id == _filterPromissory_note.customer_id)
            if _filterPromissory_note.contract_id:
                query = query.where(Contract.contract_id == _filterPromissory_note.contract_id)
            if _filterPromissory_note.year:
                query = query.where(Contract.year == _filterPromissory_note.year)
            if _filterPromissory_note.date_init:
                date_init = formattedStartEndDate(_filterPromissory_note.date_init)
                query = query.where(PromissoryNote.record_date >= date_init)
            if _filterPromissory_note.date_end:
                date_end = formattedStartEndDate("", _filterPromissory_note.date_end)
                query = query.where(PromissoryNote.record_date <= date_end)

            logger.info(f"Query: {query}")
            results = self.session_manager.session.exec(query).all()
            formatted_results = [
                {
                    "promissory_note_id": str(result.promissory_note_id),
                    "consecutive": result.consecutive,
                    "amount": float(result.amount),
                    "related_amount": float(result.related_amount) if result.related_amount else None,
                    "balance": float(result.balance),
                    "customer_id": str(result.customer_id),
                    "customer_short_name": result.customer_short_name,
                    "contract_id": str(result.contract_id),
                    "contract_short_name": result.contract_short_name,
                    "settled": result.settled,
                    "tax_amount": float(result.tax_amount),
                    "tax_id": str(result.tax_id),
                    "tax_percentage": float(result.tax_percentage) if result.tax_percentage else None,
                    "object_status_id": str(result.object_status_id),
                    "status_name": result.status_name
                }
                for result in results
            ]
            return formatted_results
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}")
            return []

    def promissory_note_related(self, _filterPromissory_note: FilterPromissoryNote):
        try:

            query = select(
                InvoicePromissoryNote.promissory_note_id,
                InvoicePromissoryNote.invoice_id,
                Invoices.folio,
                InvoicePromissoryNote.related_amount,
                InvoicePromissoryNote.related_tax_amount,
                InvoicePromissoryNote.invoice_promissory_note_date,
            ).join(
                PromissoryNote.promissory_note_id
                == InvoicePromissoryNote.promissory_note_id
            )

            if _filterPromissory_note.promissory_note_id:
                query = query.where(
                    InvoicePromissoryNote.promissory_note_id
                    == _filterPromissory_note.promissory_note_id
                )

            response = self.session_manager.session.exec(query).all()
            return response
        except Exception as e:
            logger.error(f"action_response: {e}")
            return f"Unexpected error: {str(e)}"

    def promissory_note_invoice(self, _filterPromissory_note):
        amount_related_credit_note = (
            select(
                CreditNoteInvoice.invoice_id.label("invoice_id"),
                func.coalesce(func.sum(CreditNoteInvoice.subtotal_related), 0).label("related_amount_credit_note"),
            )
            .group_by(CreditNoteInvoice.invoice_id)
            .subquery()
        )
        amount_related_payment = (
            select(
                PaymentInvoice.invoice_id.label("invoice_id"),
                func.coalesce(func.sum(PaymentInvoice.amount_related), 0).label("related_amount_payment"),
            )
            .group_by(PaymentInvoice.invoice_id)
            .subquery()
        )
        amount_related_promissory_note = (
            select(
                InvoicePromissoryNote.invoice_id.label("invoice_id"),
                func.coalesce(func.sum(InvoicePromissoryNote.related_amount), 0).label("related_amount_promissory_note"),
            )
            .group_by(InvoicePromissoryNote.invoice_id)
            .subquery()
        )

        query = (
            select(
                Invoices.invoice_id,
                Invoices.folio,
                CatFormaPagoSat.name.label("forma_pago"),
                Invoices.date_create,
                CatMonedaSat.short_name.label("currency_short_name"),
                CatInvoicingTypes.name.label("invoicing_type_name"),
                Invoices.subtotal,
                Invoices.total,
                amount_related_credit_note.c.related_amount_credit_note,
                amount_related_payment.c.related_amount_payment,
                amount_related_promissory_note.c.related_amount_promissory_note,
                (Invoices.subtotal - 
                func.coalesce(amount_related_credit_note.c.related_amount_credit_note, 0) -
                func.coalesce(amount_related_payment.c.related_amount_payment, 0) -
                func.coalesce(amount_related_promissory_note.c.related_amount_promissory_note, 0)
                ).label("balance"),
                (amount_related_credit_note.c.related_amount_credit_note +
                amount_related_payment.c.related_amount_payment +
                amount_related_promissory_note.c.related_amount_promissory_note
                ).label("total_related_amount")
            )
            .select_from(Invoices)
            .join(InvoiceClassification, InvoiceClassification.invoice_id == Invoices.invoice_id)
            .join(CatInvoicingTypes, CatInvoicingTypes.cat_invoice_type_id == InvoiceClassification.cat_invoice_type_id)
            .join(CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == Invoices.cat_moneda_sat_id)
            .join(CatFormaPagoSat, CatFormaPagoSat.cat_formapago_sat_id == Invoices.cat_formapago_sat_id)
            .outerjoin(amount_related_credit_note, amount_related_credit_note.c.invoice_id == Invoices.invoice_id)
            .outerjoin(amount_related_payment, amount_related_payment.c.invoice_id == Invoices.invoice_id)
            .outerjoin(amount_related_promissory_note, amount_related_promissory_note.c.invoice_id == Invoices.invoice_id)
            .join(ContractInvoice, ContractInvoice.invoice_id == Invoices.invoice_id)
            .join(Contract, Contract.contract_id == ContractInvoice.contract_id)
        )

        if _filterPromissory_note.company_id:
            query = query.where(Contract.company_id == _filterPromissory_note.company_id)
        if _filterPromissory_note.customer_id:
            query = query.where(Contract.customer_id == _filterPromissory_note.customer_id)
        if _filterPromissory_note.contract_id:
            query = query.where(Contract.contract_id == _filterPromissory_note.contract_id)
        if _filterPromissory_note.date_init and _filterPromissory_note.date_end:
            date_init = datetime.strptime(_filterPromissory_note.date_init + " 00:00:00", "%Y-%m-%d %H:%M:%S")
            date_end = datetime.strptime(_filterPromissory_note.date_end + " 23:59:59", "%Y-%m-%d %H:%M:%S")
            query = query.where(Invoices.date_create.between(date_init, date_end))

        results = self.session_manager.session.exec(query).all()

        formatted_results = [
            {
                "invoice_id": str(result.invoice_id),
                "folio": result.folio,
                "forma_pago": result.forma_pago,
                "date_invoice": result.date_create.isoformat() if result.date_create else "",
                "currency_short_name": result.currency_short_name,
                "invoicing_type_name": result.invoicing_type_name,
                "subtotal": float(result.subtotal) if result.subtotal else 0.0,
                "total": float(result.total) if result.total else 0.0,
                "balance": float(result.balance) if result.balance else 0.0,
                "amount_relaited": float(result.total_related_amount) if result.total_related_amount else 0.0,
            }
            for result in results
        ]

        return formatted_results



