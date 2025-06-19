from domain.repositories.electronic_postmark.electronic_postmark import ElectronicPostmarkRepository
from application.actions.custom_action import register_action
from domain.repositories.cfdis.cfdis import CFDIRepository
from infrastructure.session_manager import SessionManager
from domain.entities.invoice.invoices import Invoices
from domain.entities.credit.credit import CreditNote
from domain.utils.status_enums import DocumentTypes
from domain.utils.constants import ErrorCode, OperationType
from result import Err, Ok
import logging

logger = logging.getLogger(__name__)

@register_action("billing-collect.set-new-status.get.in")
def set_new_status(data, context):
    with SessionManager() as session_manager:
        cfdis_repository = CFDIRepository(session_manager)
        electronic_postmark_repository = ElectronicPostmarkRepository(session_manager)

        for document_id in data.get("document_ids"):
            match(data.get("cat_document_type_id")):
                case DocumentTypes.FACTURA.value:
                    cfdis_repository.change_status(Invoices, document_id, data.get("object_status_id"))
                case DocumentTypes.NOTA_CREDITO.value:
                    cfdis_repository.change_status(CreditNote, document_id, data.get("object_status_id"))
                case _:
                    return Err(ErrorCode.NOT_SUPPORTED_DOCUMENT.value)
            electronic_postmark_repository.generate_electronic_postmark_data(
                document_id, data.get("cat_document_type_id"), OperationType.REVIVIR.value
            )

        return Ok("Changed status")