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

        return Ok(repository.update_invoice_status(updateData))

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)
    
