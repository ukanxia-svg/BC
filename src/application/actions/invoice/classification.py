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
from domain.utils.status_enums import receivableReserva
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
                credit_note = get_invoice_data(context, invoice_id)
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

def get_invoice_data(context, invoice_id):
    try:
        with SessionManager() as session_manager:
            repository = BaseRepository(model=None, session=session_manager.session)
            invoice_data = repository.get_data_by_id(Invoices, invoice_id)
            if invoice_data:
                logger.info("hola")

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)
