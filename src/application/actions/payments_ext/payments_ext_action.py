import logging

import pendulum
from result import Err, Ok

from application.actions.custom_action import register_action
from domain.entities.invoice.invoices import Invoices
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from domain.repositories.payments.payment_record import PaymentRecordRepository
from domain.repositories.payments.payment_record_invoice import PaymentRecordInvoiceRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("billing-collect.payments-ext-payment-record.create.in")
def create_payment_record_from_external(data, context):
    logger.info("Creating payment record from external payments %s", context["request_id"])
    try:
        session = SessionManager().session
        with session.begin():
            payment_repository = PaymentRecordRepository(session)
            payment_repository.create(data)
            return Ok({
                "message": "Payment created successfully"
            })
    except Exception as e:
        logger.error(f"Error en sync_create_external_payment_record: {e}")
        return Err(f"{e}")

@register_action("billing-collect.payments-ext-payment-record.update.in")
def update_payment_record_from_external(data, context):
    logger.info("Updating payment record from external payments %s", context["request_id"])
    payment_id = data.get("payment_id")
    payment_data = {
        'proof_retention': data.get("proof_retention"),
        'updated_by': data.get("updated_by"),
        'updated_at': pendulum.now(tz=TZ)
    }
    try:
        session = SessionManager().session
        with session.begin():
            payment_repository = PaymentRecordRepository(session)
            payment_repository.update_external_payment_record(payment_id, payment_data)
            return Ok({
                "message": "Payment updated successfully"
            })
    except Exception as e:
        logger.error(f"Error en sync_external_payment_record: {e}")
        return Err(f"{e}")

@register_action("billing-collect.payments-ext-payment-record-invoice.create.in")
def create_payment_record_invoice_from_external(data, context):
    logger.info("Creating payment record invoice from external payments %s", context["request_id"])
    try:
        session = SessionManager().session
        with session.begin():
            payment_record_invoice_repository = PaymentRecordInvoiceRepository(session)
            payment_record_invoice_repository.create(data)
            return Ok({
                "message": "Payment record invoice created successfully"
            })
    except Exception as e:
        logger.error(f"Error en sync_create_external_payment_record_invoice: {e}")
        return Err(f"{e}")
    
@register_action("billing-collect.payments-ext-payment-record-invoice.update.in")
def update_payment_record_invoice_from_external(data, context):
    logger.info("Updating payment record invoice from external payments %s", context["request_id"])
    payment_record_invoice_id = data.get("payment_record_invoice_id")
    try:
        session = SessionManager().session
        with session.begin():
            payment_record_invoice_repository = PaymentRecordInvoiceRepository(session)
            payment_record_invoice_repository.update(payment_record_invoice_id, data)
            return Ok({
                "message": "Payment record invoice updated successfully"
            })
    except Exception as e:
        logger.error(f"Error en sync_external_payment_record_invoice: {e}")
        return Err(f"{e}")

@register_action("billing-collect.payments-ext-invoice.update.in")
def update_invoice_from_external(data, context):
    request_id = context.get("request_id")
    invoice_id = data.get("invoice_id")
    logger.info(f"Update external invoice: %s with request id %s", invoice_id, request_id)
    
    try:
        with SessionManager() as session_manager:
            data = {
                'object_status_id': data.get("object_status_id"),
                'updated_by': data.get("updated_by"),
                'updated_at': pendulum.now(tz=TZ),
            }
        
            repository = InvoiceRepository(Invoices, session_manager)
            repository.update_external_invoice(invoice_id, data)
            
            return Ok({
                "message": "Invoice updated successfully",
            })
        
    except Exception as e:
        logger.error(f"\nError at sync_invoices_external_portal action: {str(e)}, data: {data}\n")
        raise e