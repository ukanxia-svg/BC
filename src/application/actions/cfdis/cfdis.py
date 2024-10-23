import logging
from result import Err, Ok
from domain.utils.constants import ErrorCode
from application.actions.custom_action import register_action
from domain.repositories.cfdis.cfdis import CFDIRepository
from infrastructure.session_manager import SessionManager
from domain.entities.invoice.invoices import Invoices
from domain.entities.credit.credit import CreditNote
from domain.utils.status_enums import DocumentTypes

logger = logging.getLogger(__name__)

@register_action("billing-collect.set-new-status.get.in")
def set_new_status(data, context):
    with SessionManager() as session_manager:
        cfdis_repository = CFDIRepository(session_manager)

        match(data.get("cat_document_type_id")):
            case DocumentTypes.FACTURA.value:
                cfdis_repository.change_status(Invoices, data.get("document_id"), data.get("object_status_id"))
            case DocumentTypes.NOTA_CREDITO.value:
                cfdis_repository.change_status(CreditNote, data.get("document_id"), data.get("object_status_id"))
            case _:
                return Err(ErrorCode.NOT_SUPPORTED_DOCUMENT.value)

        return Ok("Changed status")