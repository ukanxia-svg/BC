from decimal import Decimal
import logging
from uuid import UUID

from result import Err, Ok
from application.actions.custom_action import register_action
from domain.repositories.payments.payments import RelationshipPaymentInvoiceRepository
from domain.utils.constants import ErrorCode
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("billing-collect.payment-invoice-application-report.get.in")
def get_payment_invoice_application_report(data, context):
    # 1 comprobacion de que se recibe la info y el evento correctamente
    logger.debug("Aplicacion de pago: Reporte de aplicaciones de pago")
    payment_id = data.get("payment_id", None)
    if payment_id is None:
        return Err(ErrorCode.INVALID_DATA.value)
    try:
        payment_id = UUID(payment_id)
    except:
        logger.error("Aplicacion de pago: El id de pago no es un uuid valido")
        return Err(ErrorCode.INVALID_DATA.value)
    logger.debug(f"Aplicacion de pago: payment_id: {payment_id}")
    # 2 comprobar que se puede consultar la base de datos con el id recibido
    try:
        with SessionManager() as session_manager:
            payment_invoice_repo = RelationshipPaymentInvoiceRepository(session=session_manager.session)
            payment_data, payment_invoice = payment_invoice_repo.get_payment_application_report(payment_id)
            payment_invoice = [deep_type_to_string(r) for r in payment_invoice]

            totals = {
                "amount_sum": Decimal("0.0"),
                "iva_sum": Decimal("0.0"),
                "total_sum": Decimal("0.0"),
            }
            for item in payment_invoice:
                totals["amount_sum"] += Decimal(item.get("amount_related", "0.0"))
                totals["iva_sum"] += Decimal(item.get("amount_tax", "0.0"))
                totals["total_sum"] += Decimal(item.get("amount_total", "0.0"))

            result = {"payment": payment_data, "payment_invoice": payment_invoice, "totals": deep_type_to_string(totals)}
    except Exception as ex:
        logger.error(f"Aplicacion de pago: Error de base de datos: {ex}")
        return Err(f"Error en generacion de reporte de aplicaciones: {ex}")
    return Ok(result)
