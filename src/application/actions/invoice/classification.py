import logging
import pendulum
from sqlalchemy.exc import IntegrityError
from result import Ok, Err
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.invoice.invoices import Invoices
from domain.utils.constants import TZ, ErrorCode

from infrastructure.session_manager import SessionManager
from domain.repositories.companies.company import CompanyRepository
from domain.repositories.companies.subsidiary import SubsidiariesRepository
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from domain.utils.replace_to_str import replace_to_str
from application.actions.custom_action import register_action
from infrastructure.session_transaction import session_transaction
from domain.entities.filter import FilterBilling
from domain.utils.status_enums import receivableReserva, DocumentTypes
from uuid_extensions import uuid7
from domain.repositories.base_repository import BaseRepository

logger = logging.getLogger(__name__)

@register_action("billing-collect.subsidiaries.list.in")
def subsidiaries_list(data, context):
    try:
        subsidiary_type_id = data.get("subsidiary_type_id")
        with SessionManager() as session_manager:
            repository = SubsidiariesRepository(Subsidiaries, session_manager)
            companies = repository.list_subsidiaries(
                subsidiary_type_id=subsidiary_type_id
            )
            return Ok(companies)

        return Ok(repository.get_invoices_by_filters(filter))
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.invoice-by-subsidiary.search.in")
def invoices_list(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)
            filter = FilterBilling(**data)

        return Ok(repository.get_invoices_for_classification(filter))

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)
    
@register_action("billing-collect.receivable.status.update.in")
def invoices_update_status(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)
            updateData = FilterBilling(**data)

        result = repository.update_invoice_status(updateData)

        for reserva in receivableReserva:
            if(data.get("status") == reserva.value):
                return create_cancellation_document(data, context)

        return Ok(result)

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

def create_cancellation_document(data, context):
    try:
        with SessionManager() as session_manager:
            reposiory_invoice = InvoiceRepository(Invoices, session_manager)
            for invoice_id in data.get("invoice_ids", []):
                credit_note = init_json_credit_note()
                credit_note = get_invoice_data(context, invoice_id, credit_note)
                credit_note = get_customer_data(context, credit_note)
                logger.info(f"entra")
    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

def init_json_credit_note():
    new_json = {}
    new_json.setdefault("credit_note_fixed_data", {})
    new_json.setdefault("credit_note_details", [])
    new_json.setdefault("credit_note_invoices", [])
    new_json.setdefault("credit_note_general_public", None)
    new_json.setdefault("credit_note_cfdi_relationship", None)
    new_json["credit_note_id"] = uuid7()
    new_json["credit_note_fixed_data"]["credit_note_fixed_data_id"] = uuid7()
    new_json["credit_note_fixed_data"]["credit_note_id"] = new_json.get("credit_note_id")
    
    return new_json
 
def get_invoice_data(context, invoice_id, credit_note):
    try:
        with SessionManager() as session_manager:
            repository = BaseRepository(model=None, session=session_manager.session)
            invoice_data = repository.get_data_by_id(Invoices, invoice_id)
            if invoice_data:
                credit_note["customer_id"] = invoice_data.customer_id
                credit_note["company_id"] = invoice_data.company_id
                credit_note["subsidiary_id"] = invoice_data.subsidiary_id
                credit_note["cost_center"] = invoice_data.cost_center
                credit_note["subtotal"] = invoice_data.subtotal
                credit_note["amount_retained"] = invoice_data.amount_retained
                credit_note["type_retained"] = invoice_data.type_retained
                credit_note["iva_amount"] = invoice_data.iva_amount
                credit_note["ieps_amount"] = invoice_data.ieps_amount
                credit_note["iva_amount_withheld"] = invoice_data.iva_amount_withheld
                credit_note["iva_cat_taxes_id"] = invoice_data.iva_cat_taxes_id
                credit_note["total"] = invoice_data.total
                credit_note["exchange_rate"] = invoice_data.exchange_rate
                credit_note["cat_document_type_id"] = DocumentTypes.DOC_CANCEL.value
                credit_note["cat_serie_id"] = invoice_data.cat_serie_id
    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

    return credit_note

def get_invoice_data(context, invoice_id, credit_note):
    try:
        with SessionManager() as session_manager:
            repository = BaseRepository(model=None, session=session_manager.session)
            invoice_data = repository.get_data_by_id(Invoices, invoice_id)
            if invoice_data:
                credit_note["credit_note_fixed_data"]["customer_id"] = customer.customer_id
    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

    return credit_note