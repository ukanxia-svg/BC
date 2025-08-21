from decimal import Decimal
import logging
import traceback

from uuid import UUID
from result import Err
from sqlalchemy import func, update
from sqlmodel import and_, desc, or_, select
from datetime import datetime

from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.contracts.contracts import Contract
from domain.entities.credit.credit import CreditNote, CreditNoteInvoice
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_names_preference import CustomerNamesPreferences
from domain.entities.customers.customers import Customers
from domain.entities.customers.customers_integration import CustomersIntegration
from domain.entities.filter import FilterPromissoryNote
from domain.entities.invoice.contract_invoice import ContractInvoice
from domain.entities.invoice.invoices import Invoices
from domain.entities.models import PaymentInvoice
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.entities.companies.company import Company
from domain.entities.promissory_note.invoice_promissory_note import (
    InvoicePromissoryNote,
)
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.promissory_note.promissory_notes import (
    PromissoryNote as ePromissoryNote,
)
from domain.entities.invoice.invoice_fix_data import InvoiceFixData

from domain.entities.promissory_note.promissory_notes_types import PromissoryNoteType
from domain.utils.data_sanitization_utils import formattedStartEndDate
from domain.utils.responses import PaginationTest
from domain.utils.status_enums import Facturas, NotasDeCredito, PromissoryNote
from domain.utils.response_message import ErrorMessage

logger = logging.getLogger(__name__)


class PromissoryNoteRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def get_promissory_note_by_id(self, promissory_note_id: UUID):
        try:
            query = select(ePromissoryNote).where(
                ePromissoryNote.promissory_note_id ==  promissory_note_id
            )
            promissory_note = self.session_manager.session.exec(query).first()
            return promissory_note
        except Exception as e:
            logger.error(e)
            return None

    def promissory_note_add(self, promissory_note):
        self.session_manager.session.add(promissory_note)

    def promissory_note_integration_update(self, promissory_note: ePromissoryNote):
        query = select(ePromissoryNote).where(
            ePromissoryNote.promissory_note_id == promissory_note.promissory_note_id)
        existing_promissory_note = self.session_manager.session.exec(query).all()
        
        if not existing_promissory_note:
            raise Exception(f"Pagare ({promissory_note.promissory_note_id})no encontrado")
        
        query = update(ePromissoryNote).where(
            ePromissoryNote.promissory_note_id == promissory_note.promissory_note_id
        ).values(
            contract_id = promissory_note.contract_id,
            object_status_id = promissory_note.object_status_id,
            promissory_note_type_id = promissory_note.promissory_note_type_id,
            tax_id = promissory_note.tax_id,
            amount = promissory_note.amount,
            tax_amount = promissory_note.tax_amount,
            consecutive = promissory_note.consecutive,
            reference = promissory_note.reference,
            settled = promissory_note.settled,
            record_date = promissory_note.record_date,
            expiration_date = promissory_note.expiration_date,
            settled_amount = promissory_note.settled_amount,
            applied_amount = promissory_note.applied_amount,
            updated_by = promissory_note.updated_by,
            updated_at = promissory_note.updated_at,
        )
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()

        
    def promissory_note_delete(self, promissory_note):
        self.session_manager.session.delete(promissory_note)

    def promissory_get_by_invoice_promissory(self, invoice_id, promissory_note_id):
        try:
            query = select(InvoicePromissoryNote).where(
                InvoicePromissoryNote.invoice_id == invoice_id,
                InvoicePromissoryNote.promissory_note_id == promissory_note_id,
            )
            existing_promissory_note = self.session_manager.session.exec(query).first()
            return existing_promissory_note
        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return None

    def total_related_amount_promissory_notes(self, promissory_note_id):
        try:
            total_related_amount = (
                select(
                    InvoicePromissoryNote.promissory_note_id,
                    func.sum(InvoicePromissoryNote.related_amount).label(
                        "total_amount_promisory_note"
                    ),
                )
                .group_by(InvoicePromissoryNote.promissory_note_id)
                .subquery()
            )

            query = (
                select(
                    ePromissoryNote.amount.label("amount"),
                    total_related_amount.c.total_amount_promisory_note.label(
                        "total_amount_promisory_note"
                    ),
                ).join(
                    total_related_amount,
                    ePromissoryNote.promissory_note_id
                    == total_related_amount.c.promissory_note_id,
                )
            ).where(ePromissoryNote.promissory_note_id == promissory_note_id)

            results = self.session_manager.session.exec(query).all()

            return results
        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return None

    def invoice_promissory_note_update(self, existing_promissory_note, updated_data):
        try:
            if existing_promissory_note:
                if "related_amount" in updated_data:
                    existing_promissory_note.related_amount += Decimal(updated_data["related_amount"])
                if "updated_by" in updated_data:
                    existing_promissory_note.updated_by = updated_data["updated_by"]
                if "updated_at" in updated_data:
                    existing_promissory_note.updated_at = updated_data["updated_at"]

                return True
            return False
        except ValueError as e:
            logger.error(f"{ErrorMessage.INVOICE_NO_FOUND.value}: {e}")
            return False
        except Exception as e:
            logger.error(f"{ErrorMessage.INVOICE_NO_FOUND.value}: {e}")
            return False

    def get_balance(self, document_id, document_type):
        try:
            match document_type:
                case "invoice":
                    query = (
                        select(
                            func.coalesce(
                                func.sum(InvoicePromissoryNote.related_amount), 0
                            ).label("related_amount"),
                        )
                        .where(InvoicePromissoryNote.invoice_id == document_id)
                        .group_by(InvoicePromissoryNote.invoice_id)
                    )
                case _:
                    amount_related_promissory_note = (
                        select(
                            InvoicePromissoryNote.promissory_note_id,
                            func.coalesce(
                                func.sum(InvoicePromissoryNote.related_amount), 0
                            ).label("related_amount"),
                        )
                        .group_by(InvoicePromissoryNote.promissory_note_id)
                        .subquery()
                    )
                    query = (
                        select(
                            ePromissoryNote,
                            (
                                ePromissoryNote.amount
                                - amount_related_promissory_note.c.related_amount
                            ).label("balance"),
                        ).join(
                            amount_related_promissory_note,
                            ePromissoryNote.promissory_note_id
                            == amount_related_promissory_note.c.promissory_note_id,
                            isouter=True,
                        )
                    ).where(ePromissoryNote.promissory_note_id == document_id)

            result = self.session_manager.session.exec(query).first()
            return result
        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return None

    def availability_invoice_promissory(self, invoice_id, related_amount):
        try:
            amount_related_credit_note = (
                select(
                    CreditNoteInvoice.invoice_id.label("invoice_id"),
                    func.coalesce(
                        func.sum(CreditNoteInvoice.subtotal_related), 0
                    ).label("related_amount_credit_note"),
                )
                .join(CreditNote, CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id)
                .where(CreditNote.object_status_id != NotasDeCredito.CANCELADO.value)
                .group_by(CreditNoteInvoice.invoice_id)
                .subquery()
            )
            amount_related_payment = (
                select(
                    PaymentInvoice.invoice_id.label("invoice_id"),
                    func.coalesce(func.sum(PaymentInvoice.amount_related), 0).label(
                        "related_amount_payment"
                    ),
                )
                .group_by(PaymentInvoice.invoice_id)
                .subquery()
            )
            amount_related_promissory_note = (
                select(
                    InvoicePromissoryNote.invoice_id.label("invoice_id"),
                    func.coalesce(
                        func.sum(InvoicePromissoryNote.related_amount), 0
                    ).label("related_amount_promissory_note"),
                )
                .group_by(InvoicePromissoryNote.invoice_id)
                .subquery()
            )

            query = (
                select(
                    Invoices.subtotal,
                    amount_related_credit_note.c.related_amount_credit_note,
                    amount_related_payment.c.related_amount_payment,
                    amount_related_promissory_note.c.related_amount_promissory_note,
                )
                .select_from(Invoices)
                .outerjoin(
                    amount_related_credit_note,
                    amount_related_credit_note.c.invoice_id == Invoices.invoice_id,
                )
                .outerjoin(
                    amount_related_payment,
                    amount_related_payment.c.invoice_id == Invoices.invoice_id,
                )
                .outerjoin(
                    amount_related_promissory_note,
                    amount_related_promissory_note.c.invoice_id == Invoices.invoice_id,
                )
                .where(Invoices.invoice_id == invoice_id)
            )

            result = self.session_manager.session.exec(query).first()

            if not result:
                return Err(ErrorMessage.INVOICE_NO_FOUND.value)

            subtotal = float(result.subtotal) if result.subtotal else 0.0
            credit_note = (
                float(result.related_amount_credit_note)
                if result.related_amount_credit_note is not None
                else 0.0
            )
            payment = (
                float(result.related_amount_payment)
                if result.related_amount_payment is not None
                else 0.0
            )
            promissory_note_related = (
                float(result.related_amount_promissory_note)
                if result.related_amount_promissory_note is not None
                else 0.0
            )

            balance = round(Decimal((credit_note + payment) - promissory_note_related), 2)
            related_amount = round(Decimal(related_amount), 2)
            if related_amount > balance:
                return Err(ErrorMessage.AMOUNT_TO_RELATE_EXCEED.value)

            return True
        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return False

    def promissory_note_list(self, _filterPromissory_note: FilterPromissoryNote):
        try:
            amount_related_promissory_note = (
                select(
                    InvoicePromissoryNote.promissory_note_id,
                    func.sum(InvoicePromissoryNote.related_amount).label(
                        "related_amount"
                    ),
                )
                .group_by(InvoicePromissoryNote.promissory_note_id)
                .subquery()
            )

            query = (
                select(
                    ePromissoryNote.promissory_note_id,
                    ePromissoryNote.consecutive.label("consecutive"),
                    ePromissoryNote.reference,
                    ePromissoryNote.expiration_date,
                    ePromissoryNote.amount,
                    amount_related_promissory_note.c.related_amount,
                    (
                        ePromissoryNote.amount
                        - amount_related_promissory_note.c.related_amount
                    ).label("balance"),
                    # func.coalesce(CustomersIntegration.customer_integration_id, Customers.customer_id).label("customer_id"),
                    # func.coalesce(CustomersIntegration.short_name, Customers.short_name).label("customer_short_name"),+
                    Customers.customer_id,
                    Customers.short_name.label("customer_short_name"),
                    Contract.contract_id,
                    Contract.short_name.label("contract_short_name"),
                    ePromissoryNote.settled,
                    ePromissoryNote.tax_amount,
                    ePromissoryNote.tax_id,
                    CatTaxes.tax_percentage,
                    ObjectStatus.object_status_id,
                    CatStatus.name.label("status_name"),
                    CatMonedaSat.short_name.label("moneda_short_name"),
                    PromissoryNoteType.name.label("promissory_note_type")
                )
                .join(
                    amount_related_promissory_note,
                    ePromissoryNote.promissory_note_id
                    == amount_related_promissory_note.c.promissory_note_id,
                    isouter=True,
                )
                .join(Contract, Contract.contract_id == ePromissoryNote.contract_id)
                .join(Customers, Customers.customer_id == Contract.customer_id)
                # .join(CustomersIntegration, 
                #       CustomersIntegration.customer_integration_id == Contract.customer_integration_id, 
                #       isouter=True
                # )
                .join(
                    CatTaxes,
                    CatTaxes.cat_tax_id == ePromissoryNote.tax_id,
                    isouter=True,
                )
                .join(
                    ObjectStatus,
                    ObjectStatus.object_status_id == ePromissoryNote.object_status_id,
                )
                .join(CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id)
                .join(
                    CatMonedaSat,
                    CatMonedaSat.cat_moneda_sat_id == Contract.cat_moneda_sat_id,
                    isouter=True,
                )
                .join(
                    PromissoryNoteType,
                    PromissoryNoteType.promissory_note_type_id == ePromissoryNote.promissory_note_type_id,
                    isouter=True,
                )
            )

            if _filterPromissory_note.company_id:
                query = query.where(
                    Contract.company_id == _filterPromissory_note.company_id
                )
            
            # if _filterPromissory_note.customer_integration_id:
            #     query = query.where(
            #         CustomersIntegration.customer_integration_id == _filterPromissory_note.customer_integration_id
            #     )
            if _filterPromissory_note.customer_id:
                query = query.where(
                    and_(Contract.customer_id == _filterPromissory_note.customer_id,
                         Contract.customer_integration_id.is_(None))
                )
            if _filterPromissory_note.contract_id:
                query = query.where(
                    Contract.contract_id == _filterPromissory_note.contract_id
                )
            if _filterPromissory_note.year:
                query = query.where(Contract.year == _filterPromissory_note.year)
            if _filterPromissory_note.date_init:
                date_init = formattedStartEndDate(_filterPromissory_note.date_init)
                query = query.where(ePromissoryNote.record_date >= date_init)
            if _filterPromissory_note.date_end:
                date_end = formattedStartEndDate("", _filterPromissory_note.date_end)
                query = query.where(ePromissoryNote.record_date <= date_end)
            if _filterPromissory_note.object_status_id:
                query = query.where(ePromissoryNote.object_status_id.in_([PromissoryNote.PENDIENTE.value,PromissoryNote.PARCIALMENTE.value]))

            query = query.order_by(ePromissoryNote.expiration_date, ePromissoryNote.consecutive)

            pagination = PaginationTest(session=self.session_manager.session, query=query, page=_filterPromissory_note.page, per_page=_filterPromissory_note.page_size)
            formatted_results = [
                {
                    "promissory_note_id": str(result.promissory_note_id),
                    "consecutive": result.consecutive,
                    "amount": float(result.amount),
                    "related_amount": (
                        float(result.related_amount) if result.related_amount else 0
                    ),
                    "balance": (
                        float(result.balance)
                        if result.related_amount
                        else float(result.amount)
                    ),
                    "customer_id": str(result.customer_id),
                    "customer_short_name": result.customer_short_name,
                    "contract_id": str(result.contract_id),
                    "contract_short_name": result.contract_short_name,
                    "settled": result.settled,
                    "tax_amount": float(result.tax_amount),
                    "tax_id": str(result.tax_id),
                    "tax_percentage": (
                        float(result.tax_percentage) if result.tax_percentage else None
                    ),
                    "object_status_id": str(result.object_status_id),
                    "status_name": result.status_name,
                    "moneda_short_name": result.moneda_short_name,
                    "reference": result.reference,
                    "expiration_date": result.expiration_date,
                    "promissory_note_type": result.promissory_note_type
                }
                for result in pagination.items 
            ]
            return {'data': formatted_results, 'page': pagination.page, 'page_size': pagination.per_page, 'total': pagination.total_records}
        except Exception as e:
            logger.error(f"{ErrorMessage.PROMISSORY_NOTE_LIST.value}: {e}")
            return []

    def promissory_note_related(self, _filterPromissory_note: FilterPromissoryNote):
        try:
            amount_related_credit_note = (
                select(
                    CreditNoteInvoice.invoice_id.label("invoice_id"),
                    func.coalesce(
                        func.sum(CreditNoteInvoice.subtotal_related), 0
                    ).label("related_amount_credit_note"),
                )
                .join(CreditNote, CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id)
                .where(CreditNote.object_status_id != NotasDeCredito.CANCELADO.value)
                .group_by(CreditNoteInvoice.invoice_id)
                .subquery()
            )
            amount_related_payment = (
                select(
                    PaymentInvoice.invoice_id.label("invoice_id"),
                    func.coalesce(func.sum(PaymentInvoice.amount_related), 0).label(
                        "related_amount_payment"
                    ),
                )
                .group_by(PaymentInvoice.invoice_id)
                .subquery()
            )
            amount_related_promissory_note = (
                select(
                    InvoicePromissoryNote.invoice_id.label("invoice_id"),
                    func.coalesce(
                        func.sum(InvoicePromissoryNote.related_amount), 0
                    ).label("related_amount_promissory_note"),
                )
                .group_by(InvoicePromissoryNote.invoice_id)
                .subquery()
            )

            query = (
                select(
                    InvoicePromissoryNote.promissory_note_id,
                    InvoicePromissoryNote.invoice_id,
                    InvoiceFixData.formatted_folio,
                    InvoicePromissoryNote.related_amount,
                    InvoicePromissoryNote.related_tax_amount,
                    InvoicePromissoryNote.invoice_promissory_note_date,
                    Invoices.subtotal,
                    Invoices.total,
                    CatTaxes.tax_percentage,
                    ePromissoryNote.tax_amount,
                    Contract.short_name,
                    amount_related_credit_note.c.related_amount_credit_note,
                    amount_related_payment.c.related_amount_payment,
                    amount_related_promissory_note.c.related_amount_promissory_note,
                    CatMonedaSat.short_name.label("moneda_short_name"),
                    CatTaxes.cat_tax_id,
                )
                .join(
                    ePromissoryNote,
                    ePromissoryNote.promissory_note_id
                    == InvoicePromissoryNote.promissory_note_id,
                )
                .join(
                    InvoiceFixData,
                    InvoicePromissoryNote.invoice_id == InvoiceFixData.invoice_id,
                )
                .join(Invoices, InvoicePromissoryNote.invoice_id == Invoices.invoice_id)
                .join(
                    Contract, InvoicePromissoryNote.contract_id == Contract.contract_id
                )
                .join(
                    CatTaxes,
                    CatTaxes.cat_tax_id == ePromissoryNote.tax_id,
                    isouter=True,
                )
                .outerjoin(
                    amount_related_credit_note,
                    amount_related_credit_note.c.invoice_id == Invoices.invoice_id,
                )
                .outerjoin(
                    amount_related_payment,
                    amount_related_payment.c.invoice_id == Invoices.invoice_id,
                )
                .outerjoin(
                    amount_related_promissory_note,
                    amount_related_promissory_note.c.invoice_id == Invoices.invoice_id,
                )
                .join(
                    CatMonedaSat,
                    CatMonedaSat.cat_moneda_sat_id == Invoices.cat_moneda_sat_id,
                    isouter=True,
                )
            )

            if _filterPromissory_note.promissory_note_id:
                query = query.where(
                    InvoicePromissoryNote.promissory_note_id
                    == _filterPromissory_note.promissory_note_id
                )

            results = self.session_manager.session.exec(query).all()

            formatted_results = []
            for result in results:
                credit_note = (
                    float(result.related_amount_credit_note)
                    if result.related_amount_credit_note is not None
                    else 0.0
                )
                payment = (
                    float(result.related_amount_payment)
                    if result.related_amount_payment is not None
                    else 0.0
                )
                promissory_note = (
                    float(result.related_amount_promissory_note)
                    if result.related_amount_promissory_note is not None
                    else 0.0
                )
                subtotal = (
                    float(result.subtotal) if result.subtotal is not None else 0.0
                )

                payed_amount = credit_note + payment
                balance = payed_amount - promissory_note

                formatted_results.append(
                    {
                        "promissory_note_id": str(result.promissory_note_id),
                        "invoice_id": str(result.invoice_id),
                        "folio": result.formatted_folio,
                        "related_amount": (
                            float(result.related_amount)
                            if result.related_amount
                            else 0.0
                        ),
                        "related_tax_amount": (
                            float(result.related_tax_amount)
                            if result.related_tax_amount
                            else 0.0
                        ),
                        "invoice_promissory_note_date": (
                            result.invoice_promissory_note_date.isoformat()
                            if result.invoice_promissory_note_date
                            else None
                        ),
                        "subtotal": subtotal,
                        "total": float(result.total) if result.total else 0.0,
                        "tax_amount": (
                            float(result.tax_amount) if result.tax_amount else 0.0
                        ),
                        "tax_percentage": (
                            float(result.tax_percentage)
                            if result.tax_percentage
                            else None
                        ),
                        "contract_short_name": result.short_name,
                        "balance": balance,
                        "moneda_short_name": result.moneda_short_name,
                        "cat_tax_id": result.cat_tax_id,
                    }
                )

            logger.debug(f"Formatted results: {formatted_results}")

            return formatted_results
        except Exception as e:
            logger.error(f"{ErrorMessage.PROMISSORY_NOTE_LIST.value}: {e}")
            return []

    def promissory_note_invoice(self, _filterPromissory_note: FilterPromissoryNote):
        try:
            amount_related_credit_note = (
                select(
                    CreditNoteInvoice.invoice_id.label("invoice_id"),
                    func.coalesce(
                        func.sum(CreditNoteInvoice.subtotal_related), 0
                    ).label("related_amount_credit_note"),
                )
                .join(CreditNote, CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id)
                .where(CreditNote.object_status_id != NotasDeCredito.CANCELADO.value)
                .group_by(CreditNoteInvoice.invoice_id)
                .subquery()
            )
            amount_related_payment = (
                select(
                    PaymentInvoice.invoice_id.label("invoice_id"),
                    func.coalesce(func.sum(PaymentInvoice.amount_related), 0).label(
                        "related_amount_payment"
                    ),
                )
                .group_by(PaymentInvoice.invoice_id)
                .subquery()
            )
            amount_related_promissory_note = (
                select(
                    InvoicePromissoryNote.invoice_id.label("invoice_id"),
                    func.coalesce(
                        func.sum(InvoicePromissoryNote.related_amount), 0
                    ).label("related_amount_promissory_note"),
                )
                .group_by(InvoicePromissoryNote.invoice_id)
                .subquery()
            )

            query = (
                select(
                    Invoices.invoice_id,
                    InvoiceFixData.formatted_folio,
                    CatFormaPagoSat.name.label("forma_pago"),
                    Invoices.date_create,
                    CatMonedaSat.short_name.label("currency_short_name"),
                    CatInvoicingTypes.name.label("invoicing_type_name"),
                    Invoices.subtotal,
                    Invoices.total,
                    amount_related_credit_note.c.related_amount_credit_note,
                    amount_related_payment.c.related_amount_payment,
                    amount_related_promissory_note.c.related_amount_promissory_note,
                )
                .select_from(Invoices)
                .join(
                    InvoiceClassification,
                    InvoiceClassification.invoice_id == Invoices.invoice_id,
                    isouter=True
                )
                .join(
                    CatInvoicingTypes,
                    CatInvoicingTypes.cat_invoice_type_id
                    == InvoiceClassification.cat_invoice_type_id,
                    isouter=True
                )
                .join(
                    CatMonedaSat,
                    CatMonedaSat.cat_moneda_sat_id == Invoices.cat_moneda_sat_id,
                )
                .join(
                    CatFormaPagoSat,
                    CatFormaPagoSat.cat_formapago_sat_id
                    == Invoices.cat_formapago_sat_id,
                    isouter=True
                )
                .outerjoin(                                                                                                             
                    amount_related_credit_note,
                    amount_related_credit_note.c.invoice_id == Invoices.invoice_id,
                )
                .outerjoin(
                    amount_related_payment,
                    amount_related_payment.c.invoice_id == Invoices.invoice_id,
                )
                .outerjoin(
                    amount_related_promissory_note,
                    amount_related_promissory_note.c.invoice_id == Invoices.invoice_id,
                )
                .join(
                    ContractInvoice, ContractInvoice.invoice_id == Invoices.invoice_id
                )
                .join(Contract, Contract.contract_id == ContractInvoice.contract_id)
                .join(InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id)
            )

            if _filterPromissory_note.company_id:
                query = query.where(
                    Contract.company_id == _filterPromissory_note.company_id
                )
            
            elif _filterPromissory_note.customer_id:
                query = query.where( Contract.customer_id == _filterPromissory_note.customer_id )
                
            if _filterPromissory_note.contract_id:
                query = query.where(
                    Contract.contract_id == _filterPromissory_note.contract_id
                )
                
            if _filterPromissory_note.date_init and _filterPromissory_note.date_end:
                date_init = datetime.strptime(
                    _filterPromissory_note.date_init + " 00:00:00", "%Y-%m-%d %H:%M:%S"
                )
                date_end = datetime.strptime(
                    _filterPromissory_note.date_end + " 23:59:59", "%Y-%m-%d %H:%M:%S"
                )
                query = query.where(Invoices.date_invoice.between(date_init, date_end))

            ObjectValidate = [Facturas.PAGADA.value, Facturas.PAGADA_PARCIALMENTE.value]
            query = query.where(Invoices.object_status_id.in_(ObjectValidate))

            results = self.session_manager.session.exec(query).all()

            formatted_results = []
            for result in results:
                credit_note = Decimal(result.related_amount_credit_note or 0)
                payment = Decimal(result.related_amount_payment or 0)
                promissory_note_related = Decimal(result.related_amount_promissory_note or 0)

                payed_amount = credit_note + payment
                balance = payed_amount - promissory_note_related

                if round(balance, 2) > Decimal('0'):
                    formatted_results.append(
                        {
                            "invoice_id": str(result.invoice_id),
                            "folio": result.formatted_folio,
                            "forma_pago": result.forma_pago,
                            "date_invoice": (
                                result.date_create.isoformat() if result.date_create else ""
                            ),
                            "currency_short_name": result.currency_short_name,
                            "invoicing_type_name": result.invoicing_type_name,
                            "subtotal": str(result.subtotal) if result.subtotal is not None else '0',
                            "total": str(result.total) if result.total is not None else '0',
                            "balance": str(balance) if balance >= 0 else '0',
                            "amount_relaited": str(promissory_note_related) if promissory_note_related >= 0 else '0',
                            "import_paiment": str(payed_amount) if payed_amount >= 0 else '0',
                        }
                    )

            return formatted_results
        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return []

    def promissory_notes_list(self, promissory_note_id):
        try:
            query = select(InvoicePromissoryNote).where(
                InvoicePromissoryNote.promissory_note_id == promissory_note_id
            )
            promissory_note = self.session_manager.session.exec(query).all()

            return promissory_note
        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return None

    def get_contracts_invoice_id(self, invoice_id):
        try:
            query = select(ContractInvoice.contract_id).where(
                ContractInvoice.invoice_id == invoice_id
            )
            contracts = self.session_manager.exec(query).all()
            return contracts
        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return None

    def get_promissory_notes_ids(self, promissory_note_ids):
        query = select(InvoicePromissoryNote).where(InvoicePromissoryNote.invoice_promissory_note_id.in_(promissory_note_ids))

        promissory_notes_result = self.session_manager.exec(query).all()

        return promissory_notes_result 

class InvoicePromissoryNoteRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def promissory_note_add(self, invoice_promissory_note):
        self.session_manager.add(invoice_promissory_note)

    def promissory_note_delete(self, invoice_promissory_note):
        self.session_manager.delete(invoice_promissory_note)

    def get_invoice_promissory_note(self, invoice_id):
        query = select(InvoicePromissoryNote).where(
            InvoicePromissoryNote.invoice_id == invoice_id
        ).order_by(desc(InvoicePromissoryNote.created_at))

        invoice_promissory_note = self.session_manager.exec(query).all()

        return invoice_promissory_note

    def get_invoice_promissory_note_once(self, invoice_id, promissory_note_id):
        query = (
            select(InvoicePromissoryNote)
            .where(InvoicePromissoryNote.invoice_id == invoice_id)
            .where(InvoicePromissoryNote.promissory_note_id == promissory_note_id)
        )

        invoice_promissory_note = self.session_manager.session.exec(query).one_or_none()

        return invoice_promissory_note

    def promissory_note_list_by_contract_customer_company(
        self, contract_id=None, customer_id=None, company_id=None
    ):
        try:
            amount_related_promissory_note = (
                select(
                    InvoicePromissoryNote.promissory_note_id,
                    func.sum(InvoicePromissoryNote.related_amount).label(
                        "related_amount"
                    ),
                )
                .group_by(InvoicePromissoryNote.promissory_note_id)
                .subquery()
            )

            query = (
                select(
                    ePromissoryNote.promissory_note_id,
                    ePromissoryNote.consecutive,
                    ePromissoryNote.amount,
                    amount_related_promissory_note.c.related_amount,
                    (
                        ePromissoryNote.amount
                        - amount_related_promissory_note.c.related_amount
                    ).label("balance"),
                    # func.coalesce(CustomersIntegration.customer_integration_id, Customers.customer_id).label("customer_id"),
                    # func.coalesce(CustomersIntegration.short_name, Customers.short_name).label("customer_short_name"),
                    Customers.customer_id,
                    Customers.short_name.label("customer_short_name"),
                    Contract.contract_id,
                    Contract.short_name.label("contract_short_name"),
                    ePromissoryNote.settled,
                    ePromissoryNote.tax_amount,
                    ePromissoryNote.tax_id,
                    CatTaxes.tax_percentage,
                    ePromissoryNote.object_status_id,
                    CatStatus.name.label("status_name"),
                    ePromissoryNote.expiration_date,
                )
                .join(
                    amount_related_promissory_note,
                    ePromissoryNote.promissory_note_id
                    == amount_related_promissory_note.c.promissory_note_id,
                    isouter=True,
                )
                .join(Contract, Contract.contract_id == ePromissoryNote.contract_id)
                .join(Customers, Customers.customer_id == Contract.customer_id)
                # .join(CustomersIntegration, CustomersIntegration.customer_integration_id == Contract.customer_integration_id, isouter=True)
                .join(
                    CatTaxes,
                    CatTaxes.cat_tax_id == ePromissoryNote.tax_id,
                    isouter=True,
                )
                .join(
                    ObjectStatus,
                    ObjectStatus.object_status_id == ePromissoryNote.object_status_id,
                )
                .join(CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id)
                .order_by(ePromissoryNote.expiration_date.asc())
            )

            query = query.where(ePromissoryNote.object_status_id.in_([
                PromissoryNote.PENDIENTE.value,
                PromissoryNote.PARCIALMENTE.value
                ]))

            if company_id:
                query = query.where(Contract.company_id == company_id)
            if customer_id:
                query = query.where(
                    or_(
                        and_(Contract.customer_id == customer_id, Contract.customer_integration_id.is_(None)),
                        Contract.customer_integration_id == customer_id
                    )
                )
            if contract_id:
                query = query.where(Contract.contract_id == contract_id)

            promissory_notes_list = self.session_manager.exec(query).all()
            formatted_results = [
                {
                    "promissory_note_id": str(promissory_note.promissory_note_id),
                    "consecutive": promissory_note.consecutive,
                    "amount": float(promissory_note.amount),
                    "related_amount": (
                        float(promissory_note.related_amount)
                        if promissory_note.related_amount
                        else 0
                    ),
                    "balance": (
                        float(promissory_note.balance)
                        if promissory_note.related_amount
                        else float(promissory_note.amount)
                    ),
                    "customer_id": str(promissory_note.customer_id),
                    "customer_short_name": promissory_note.customer_short_name,
                    "contract_id": str(promissory_note.contract_id),
                    "contract_short_name": promissory_note.contract_short_name,
                    "settled": promissory_note.settled,
                    "tax_amount": float(promissory_note.tax_amount),
                    "tax_id": str(promissory_note.tax_id),
                    "tax_percentage": (
                        float(promissory_note.tax_percentage)
                        if promissory_note.tax_percentage
                        else None
                    ),
                    "object_status_id": str(promissory_note.object_status_id),
                    "status_name": promissory_note.status_name,
                    "expiration_date": promissory_note.expiration_date,
                }
                for promissory_note in promissory_notes_list
            ]
            return formatted_results
        except Exception as e:
            logger.error(
                f"Error en la función 'promissory_note_list_by_contract_customer_company': {e}"
            )
            logger.error(traceback.format_exc())
            return []

    def insert_invoice_promissory_notes(self, payment_invoice_promissory_note):
        self.session_manager.add(payment_invoice_promissory_note)

    def update_promissory_notes_object_status(self, promissory_note_id, new_status_id):
        try:
            promissory_note = (
                self.session_manager.query(ePromissoryNote)
                .filter_by(promissory_note_id=promissory_note_id)
                .first()
            )

            if promissory_note:
                promissory_note.object_status_id = new_status_id
                self.session_manager.add(promissory_note)
        except Exception as e:
            raise e

    def get_balance_promissory_note(self, promissory_note_id):

        query_amount_related_promissory_note = (
            select(
                func.coalesce(func.sum(InvoicePromissoryNote.related_amount), 0).label(
                    "related_amount"
                ),
            )
            .where(InvoicePromissoryNote.promissory_note_id == promissory_note_id)
        )

        amount_related_promissory_note = self.session_manager.exec(query_amount_related_promissory_note).one_or_none()


        query = (
            select(
                ePromissoryNote,
                (
                    ePromissoryNote.amount
                    - amount_related_promissory_note
                ).label("balance"),
            )
        ).where(ePromissoryNote.promissory_note_id == promissory_note_id)

        result = self.session_manager.exec(query).first()
        
        return result

    def get_promissory_note_id(self, promissory_note_id):
        query = select(ePromissoryNote).where(
            ePromissoryNote.promissory_note_id == promissory_note_id
        )

        get_promissory_note = self.session_manager.exec(query).one_or_none()

        return get_promissory_note

    def get_data_promissory_note_invoice(self, invoice_promissory_note_id):
        query = (
            select(
                Contract.short_name.label("contract_short_name"),
                InvoiceFixData.formatted_folio.label("formatted_folio"),
                ePromissoryNote.record_date.label("promissory_note_date"),
                ePromissoryNote.expiration_date.label("promissory_note_expiration_date"),
                ePromissoryNote.created_by.label("promissory_note_created_by"),
                InvoicePromissoryNote.related_amount.label("promissory_note_related_amount"),
                ePromissoryNote.amount.label("promissory_note_amount"),
                ePromissoryNote.promissory_note_id.label("promissory_note_id"),
                ePromissoryNote.created_at.label("promissory_note_created_at"),
                ePromissoryNote.reference.label("promissory_note_consecutive"),
            )
            .join(Contract, Contract.contract_id == InvoicePromissoryNote.contract_id)
            .join(Invoices, Invoices.invoice_id == InvoicePromissoryNote.invoice_id)
            .join(
                ePromissoryNote,
                ePromissoryNote.promissory_note_id == InvoicePromissoryNote.promissory_note_id,
            )
            .join(
                    InvoiceFixData,
                     InvoiceFixData.invoice_id == InvoicePromissoryNote.invoice_id,
                )
            .where(
            InvoicePromissoryNote.invoice_promissory_note_id == invoice_promissory_note_id
        ))

        result_data_promissory_note_invoice = self.session_manager.exec(query).one_or_none()  

        return result_data_promissory_note_invoice

    def get_balance_promissory_note_by_date(self, promissory_note_id, created_at):
        print("promissory_note_id", promissory_note_id)

        promissory_note_invoice_related = (select(func.coalesce(func.sum(InvoicePromissoryNote.related_amount), 0).label(
                    "related_amount"
                ),).where(
                InvoicePromissoryNote.promissory_note_id == promissory_note_id,
                InvoicePromissoryNote.created_at <= created_at
            ))

        promissory_note_invoice_related = self.session_manager.exec(promissory_note_invoice_related).all()

        query = (
            select(
                (
                    ePromissoryNote.amount
                ).label("total_balance"),
            )
        ).where(ePromissoryNote.promissory_note_id == promissory_note_id)

        result = self.session_manager.exec(query).first()

        fotmates_result = {
            "promissory_note_invoice_related": promissory_note_invoice_related,
            "total_balance": result
        }

        return fotmates_result

    def get_balance_invoice_promissory_notes(self, invoice_data):
        if hasattr(invoice_data, 'invoice_id'):
            invoice_id = invoice_data.invoice_id
        else:
            invoice_id = invoice_data

        balance = 0

        credit_note_related = select(
            func.coalesce(func.sum(CreditNoteInvoice.subtotal_related), 0).label(
                "credit_note_related"
            )
        ).join(
            CreditNote, CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id
        ).where(
            (CreditNoteInvoice.invoice_id == invoice_id) &
            (CreditNote.object_status_id != NotasDeCredito.CANCELADO.value) 
        )

        credit_note_related = self.session_manager.exec(credit_note_related).one_or_none()

        payment_invoice_related = select(
            func.coalesce(func.sum(PaymentInvoice.amount_related), 0) +
            func.coalesce(func.sum(PaymentInvoice.financial_expense), 0)
        ).where(PaymentInvoice.invoice_id == invoice_id)

        payment_invoice_related = self.session_manager.exec(payment_invoice_related).one_or_none()

        payment_invoice_related = payment_invoice_related or 0
        credit_note_related = credit_note_related or 0

        if isinstance(payment_invoice_related, list) or isinstance(credit_note_related, list):
            raise Exception("Expected a scalar value, but got a list")

        balance = round((float(payment_invoice_related) + float(credit_note_related)), 2)

        return balance

    def exist_promissory_note_invoice(self, contract_id, invoice_id, promissory_note):

        query = select(InvoicePromissoryNote).where(
            and_(
                InvoicePromissoryNote.contract_id == contract_id,
                InvoicePromissoryNote.invoice_id == invoice_id,
                InvoicePromissoryNote.promissory_note_id == promissory_note)
        )

        exist_promissory_note_invoice = self.session_manager.exec(query).first()        
        return exist_promissory_note_invoice

    def get_invoice_promissory_note_notification(self, invoice_promissory_note_id, invoiceid = None):
        if invoiceid:
            where_clause = and_(
                ePromissoryNote.promissory_note_id == invoice_promissory_note_id,
                InvoicePromissoryNote.invoice_id == invoiceid 
            )
        else:
            where_clause = InvoicePromissoryNote.invoice_promissory_note_id == invoice_promissory_note_id
        
        amount_related_promissory_note = (
            select(
                InvoicePromissoryNote.promissory_note_id,
                func.sum(InvoicePromissoryNote.related_amount).label("total_pagado"),
            )
            .group_by(InvoicePromissoryNote.promissory_note_id)
            .subquery()
        )
        
        query =  (
            select(
                Contract.short_name,
                func.coalesce(CustomerNames.name, InvoiceFixData.name).label('customer_name'),
                Customers.name,
                ePromissoryNote.reference,
                PromissoryNoteType.name.label('promissory_note_type'),
                ePromissoryNote.expiration_date,
                ePromissoryNote.amount,
                amount_related_promissory_note.c.total_pagado, 
                InvoiceFixData.formatted_folio.label('formatted_folio'),
                InvoicePromissoryNote.related_amount,
                InvoicePromissoryNote.invoice_promissory_note_date,
                InvoicePromissoryNote.created_by.label('user')
            )
            .join(Contract, Contract.contract_id == InvoicePromissoryNote.contract_id)
            .join(InvoiceFixData, InvoiceFixData.invoice_id == InvoicePromissoryNote.invoice_id)
            .join(ePromissoryNote, ePromissoryNote.promissory_note_id == InvoicePromissoryNote.promissory_note_id)
            .join(PromissoryNoteType, PromissoryNoteType.promissory_note_type_id == ePromissoryNote.promissory_note_type_id)
            .join(Customers, Customers.customer_id == InvoiceFixData.customer_id)
            .join(CustomerNames, CustomerNames.customer_name_id == InvoiceFixData.customer_name_id, isouter=True)
            .join(
                amount_related_promissory_note,
                amount_related_promissory_note.c.promissory_note_id == InvoicePromissoryNote.promissory_note_id,
                isouter=True,
            )
            .where(where_clause)
        )

        promissory_note_config = self.session_manager.exec(query).one_or_none()

        if promissory_note_config:
            total_amount = round(promissory_note_config.amount, 2)
            related_amount = round(promissory_note_config.related_amount, 2)
            promissory_note_config = {
                'name':promissory_note_config.name,
                'total_amount': (f"{total_amount:,}"),
                'reference':promissory_note_config.reference,
                'short_name':promissory_note_config.short_name,
                'customer_name':promissory_note_config.customer_name,
                'related_amount':(f"{related_amount:,}"),
                'expiration_date':promissory_note_config.expiration_date.strftime('%d/%m/%Y'),
                'formatted_folio':promissory_note_config.formatted_folio,
                'promissory_note_type':promissory_note_config.promissory_note_type,
                'invoice_promissory_note_date':promissory_note_config.invoice_promissory_note_date.strftime('%d/%m/%Y'),
                'user': promissory_note_config.user,
                'total_pagado': (f"{promissory_note_config.total_pagado:,}")
            }

        return promissory_note_config

    def get_amount_related_invoice(self, invoice_id):
        query = select(
            func.coalesce(
                func.sum(InvoicePromissoryNote.related_amount), 0)
                .label("related_amount_invoice")
        ).where(InvoicePromissoryNote.invoice_id == invoice_id)

        amount_related_invoice = self.session_manager.session.exec(query).all()

        return amount_related_invoice

    def get_invoice_promissory_note_by_ids(self, ids):
        query = (
            select(InvoicePromissoryNote)
            .where(InvoicePromissoryNote.invoice_promissory_note_id.in_(ids))
        )
        invoice_promissory_note = self.session_manager.session.exec(query).all()

        return invoice_promissory_note
    
    def get_invoice_promissory_note_by_promissory_note(self, id):
        query = (
            select(InvoicePromissoryNote)
            .where(InvoicePromissoryNote.promissory_note_id == id)
        )
        invoice_promissory_note = self.session_manager.session.exec(query).all()

        return invoice_promissory_note
    
def build_promissory_note_html(
        title: str,
        customer_name: str,
        name: str,
        short_name: str,
        reference: str,
        promissory_note_type: str,
        expiration_date: str,
        total_amount: str,
        formatted_folio: str,
        related_amount: str,
        invoice_pro: str,
        user: str,
        total_pagado: str
    ) -> str:
        return f"""
        <!DOCTYPE html>
        <html lang="es">
            <head>
                <meta charset="UTF-8">
                <title>Resumen del Pago</title>
                <link href="https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;600&display=swap" rel="stylesheet">
                <style>
                    body {{
                        font-family: 'Poppins', sans-serif;
                        margin: 0;
                        padding: 0;
                        background-color: #f9f9f9;
                        color: #333;
                    }}
                    .container {{
                        max-width: 900px;
                        margin: 30px auto;
                        background-color: #ffffff;
                        border-radius: 8px;
                        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                        overflow: hidden;
                    }}
                    .header {{
                        background-color: #86D3FF;
                        color: #000;
                        padding: 20px;
                        text-align: center;
                        font-size: 20px;
                        font-weight: bold;
                    }}
                    .table-container {{
                        padding: 20px;
                        text-align: left;
                    }}
                    table {{
                        text-align: left;
                        border-collapse: collapse;
                        min-width: 600px;
                    }}
                    td {{
                        padding: 6px 12px;
                        vertical-align: top;
                    }}
                    td.label {{
                        font-weight: bold;
                        text-align: right;
                        white-space: nowrap;
                        width: 180px; 
                    }}
                    td.value {{
                        text-align: left;
                    }}
                    .footer {{
                        font-size: 12px;
                        color: #888;
                        text-align: center;
                        padding: 15px;
                        background-color: #f1f1f1;
                    }}
                    hr {{
                        border: 0;
                        border-top: 1px solid #e0e0e0;
                        margin: 20px 0;
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">{title}</div>

                    <div class="table-container">
                        <table>
                            <tbody>
                                <tr><td class="label">Razón Social:</td><td class="value">{customer_name}</td></tr>
                                <tr><td class="label">Cliente:</td><td class="value">{name}</td></tr>
                                <tr><td class="label">Contrato:</td><td class="value">{short_name}</td></tr>
                                <tr><td class="label">Documento:</td><td class="value">{reference}</td></tr>
                                <tr><td class="label">Tipo Pagaré:</td><td class="value">{promissory_note_type}</td></tr>
                                <tr><td class="label">Vencimiento:</td><td class="value">{expiration_date}</td></tr>
                                <tr><td class="label">Monto Docto:</td><td class="value">{total_amount}</td></tr>
                                <tr><td class="label"># Total Pagado:</td><td class="value">{total_pagado}</td></tr>
                            </tbody>
                        </table>
                    </div>

                    <hr>

                    <div class="table-container">
                        <table>
                            <tbody>
                                <tr><td class="label"># Factura:</td><td class="value">{formatted_folio}</td></tr>
                                <tr><td class="label">Monto Relacionado:</td><td class="value">{related_amount}</td></tr>
                                <tr><td class="label">Fecha Aplicación:</td><td class="value">{invoice_pro}</td></tr>
                                <tr><td class="label">Usuario:</td><td class="value">{user}</td></tr>
                            </tbody>
                        </table>
                    </div>

                    <div class="footer">
                        Este correo es generado automáticamente. Por favor, no responda a este mensaje.
                    </div>
                </div>
            </body>
        </html>
    """