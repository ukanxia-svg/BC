import logging

from result import Err, Ok
from sqlalchemy.exc import IntegrityError

from application.actions.custom_action import register_action
from domain.entities.filter import FilterBilling
from domain.entities.invoice.invoices import Invoices
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from domain.utils.constants import ErrorCode
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)


@register_action("billing-collect.document-to-cancellation.search.in")
def document_list(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)
            filter = FilterBilling(**data)

        return Ok(repository.get_invoices_for_classification(filter))

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}",
            stack_info=True,
            exc_info=True,
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)
