import logging

from result import Err, Ok
from sqlalchemy.exc import IntegrityError

from application.actions.custom_action import register_action
from application.actions.invoice.classification import (
    create_cancellation_document,
)
from application.events_manager import DOMAIN_EVENTS
from domain.entities.catalogs.cat_documents_type import GeneralDocument
from domain.entities.filter import FilterBilling
from domain.entities.invoice.invoices import Invoices
from domain.repositories.credit.credit import CreditNoteRepository
from domain.repositories.invoice.classification_repository import ClassificationRepository
from domain.repositories.payments.payments import PaymentRepository
from domain.utils.constants import ErrorCode
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.status_enums import (DocumentTypes, Facturas, NotasDeCredito,
                                       PagosCopan)
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)


@register_action("billing-collect.document-to-cancellate.search.in")
def document_list(data, context):
    try:
        with SessionManager() as session_manager:
            if data.get("cat_document_type_id") == DocumentTypes.FACTURA.value:
                object_status_ids = (
                    Facturas.PENDIENTE_DE_ENTREGA.value,
                    Facturas.PENDIENTE_DE_PAGO.value,
                    Facturas.SUSTITUCION.value,
                    Facturas.PAGADA_PARCIALMENTE.value,
                    Facturas.EN_TRANSITO.value,
                )
                filter = FilterBilling(
                    **data,
                    object_status_ids=object_status_ids,
                )
                repository = ClassificationRepository(Invoices, session_manager)
                result = repository.get_invoices_for_classification(filter)
            elif data.get("cat_document_type_id") in (
                DocumentTypes.NOTA_CREDITO.value,
                DocumentTypes.N_CREDITO_SOCIO.value,
                DocumentTypes.CARGO_DIVERSO.value,
            ):
                object_status_ids = (
                    NotasDeCredito.RELACIONADA.value,
                    NotasDeCredito.PENDIENTE_DE_RELACIONAR.value,
                    NotasDeCredito.POR_APLICAR.value,
                    NotasDeCredito.PAGADO_PARCIALMENTE.value,
                    NotasDeCredito.PARCIALMENTE_APLICADO.value,
                )
                repository = CreditNoteRepository(session_manager)
                filter = FilterBilling(
                    **data,
                    object_status_ids=object_status_ids,
                )
                result = repository.get_credit_note_for_balance_cancellation(
                    filter,
                )
            elif data.get("cat_document_type_id") == DocumentTypes.PAGO.value:
                object_status_ids = (
                    PagosCopan.CREADO.value,
                    PagosCopan.SIN_APLICAR.value,
                    PagosCopan.PARCIALMENTE_APLICADO.value,
                )
                repository = PaymentRepository(session_manager.session)
                filter = FilterBilling(
                    **data,
                    object_status_ids=object_status_ids,
                )
                result = repository.get_payment_for_balance_cancellation(
                    filter,
                )
            else:
                return Err(ErrorCode.NOT_SUPPORTED_DOCUMENT.value)

        return Ok(result)
    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}",
            stack_info=True,
            exc_info=True,
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)


@register_action("billing-collect.balance-documents-cancel.update.in")
def cancel_blance_document(data, context):
    try:
        email=context.get("email", "")
        with SessionManager() as session_manager:
            doc_type = data.get("cat_document_type_id")
            if doc_type == DocumentTypes.FACTURA.value:
                repository = ClassificationRepository(Invoices, session_manager)
                data["object_status_id"] = Facturas.PAGADA.value
                data, result, doc_cancel = create_cancellation_document(data, context, session_manager)
                data.pop("comment", None)
                updateData = GeneralDocument(**data)

                count = repository.update_invoice_field(updateData, email=email)
                result["count"] = count
            elif doc_type in (
                DocumentTypes.NOTA_CREDITO.value,
                DocumentTypes.N_CREDITO_SOCIO.value,
                DocumentTypes.CARGO_DIVERSO.value,
            ):
                repository = CreditNoteRepository(session_manager)
                estado_pagado = NotasDeCredito.PAGADO_TOTALMENTE.value
                data["object_status_id"] = estado_pagado
                data["comment"] = "SALDO CANCELADO DE NOTA DE CREDITO"
                data, result, doc_cancel = create_cancellation_document(data, context, session_manager)
                result = {"count": 0, "response": "Sin doc cancel"}
                data.pop("comment", None)
                updateData = GeneralDocument(**data)

                count = repository.update_credit_note_field(updateData)
                result["count"] = count
            elif doc_type == DocumentTypes.PAGO.value:
                repository = PaymentRepository(session_manager.session)
                data["object_status_id"] = PagosCopan.TOTALMENTE_APLICADO.value
                data["comment"] = "SALDO CANCELADO DE PAGO"
                data, result, doc_cancel = create_cancellation_document(data, context, session_manager)
                result = {"count": 1, "response": "Sin doc cancel"}
                data.pop("comment", None)
                updateData = GeneralDocument(**data)

                count = repository.update_payment_field(updateData)
                result["count"] = count
            else:
                return Err(ErrorCode.NOT_SUPPORTED_DOCUMENT.value)

            if data.get("document_ids") and doc_cancel:
                data_out = {
                    "document_ids": [doc_cancel],
                    "cat_document_type_id": doc_type
                }
                DOMAIN_EVENTS[context["event"]][0]["data"] = deep_type_to_string(
                    data_out
                )

        return Ok(result)
    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}",
            stack_info=True,
            exc_info=True,
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)
