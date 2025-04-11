import logging

import pendulum
from uuid_extensions import uuid7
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
    payload = {
        "payment_record_id": data["payment_record_id"],
        "date_payment_record": data["date_payment_record"],
        "customer_id": data["customer_id"],
        "company_id": data["company_id"],
        "subsidiary_id": data["subsidiary_id"],
        "cat_moneda_sat_id": data["cat_moneda_sat_id"],
        "total_amount": data["total_amount"],
        "subtotal_amount": data["subtotal_amount"],
        "cat_tax_id": data["cat_tax_id"],
        "tax_amount": data["tax_amount"],
        "financial_expense": data["financial_expense"],
        "retention": data["retention"],
        "reference_bankfeed": data["reference_bankfeed"],
        "bank_account": data["bank_account"],
        "proof_retention": data.get("proof_retention", False),
        "proof_payment": data.get("proof_payment", False),
        "proof_extra": data.get("proof_extra", False),
        "object_status_id": data["object_status_id"],
        "cat_formapago_sat_id": data["cat_formapago_sat_id"],
        "user_id": data["user_id"],
        "reason_rejection": data["reason_rejection"],
        "process_date": data["process_date"],
        "created_at": data["created_at"],
        "created_by": data["created_by"],
        "updated_by": data["updated_by"],
        "updated_at": data["updated_at"],
    }

    if data.get("proof_payment") is True:
        payload["proof_payment_archive"] = data["proof_payment_archive"]
        payload["proof_payment_date"] = data["proof_payment_date"]
    elif data.get("proof_payment") is False:
        payload["proof_payment_archive"] = None
        payload["proof_payment_date"] = None

    if data.get("proof_retention") is True:
        payload["proof_retention_archive"] = data["proof_retention_archive"]
        payload["proof_retention_date"] = data["proof_retention_date"]
    elif data.get("proof_retention") is False:
        payload["proof_retention_archive"] = None
        payload["proof_retention_date"] = None

    if data.get("proof_extra") is True:
        payload["proof_extra_archive"] = data["proof_extra_archive"]
        payload["proof_extra_date"] = data["proof_extra_date"]
    elif data.get("proof_extra") is False:
        payload["proof_extra_archive"] = None
        payload["proof_extra_date"] = None

    try:
        with SessionManager() as session_manager:
            payment_repository = PaymentRecordRepository(session_manager)
            payment_repository.create(payload)
            return Ok({
                "message": "Payment created successfully"
            })
    except Exception as e:
        logger.error(f"Error en sync_create_external_payment_record: {e}")
        return Err(f"{e}")

@register_action("billing-collect.payments-ext-payment-record.update.in")
def update_payment_record_from_external(data, context):
    logger.info("Updating payment record from external payments %s", context["request_id"])
    payment_record_id = data.get("payment_record_id")
    payload = {
        "payment_record_id": data["payment_record_id"],
        "date_payment_record": data["date_payment_record"],
        "customer_id": data["customer_id"],
        "company_id": data["company_id"],
        "subsidiary_id": data["subsidiary_id"],
        "cat_moneda_sat_id": data["cat_moneda_sat_id"],
        "total_amount": data["total_amount"],
        "subtotal_amount": data["subtotal_amount"],
        "cat_tax_id": data["cat_tax_id"],
        "tax_amount": data["tax_amount"],
        "financial_expense": data["financial_expense"],
        "retention": data["retention"],
        "reference_bankfeed": data["reference_bankfeed"],
        "bank_account": data["bank_account"],
        "proof_retention": data.get("proof_retention", False),
        "proof_payment": data.get("proof_payment", False),
        "proof_extra": data.get("proof_extra", False),
        "object_status_id": data["object_status_id"],
        "cat_formapago_sat_id": data["cat_formapago_sat_id"],
        "user_id": data["user_id"],
        "reason_rejection": data["reason_rejection"],
        "process_date": data["process_date"],
        "created_at": data["created_at"],
        "created_by": data["created_by"],
        "updated_by": data["updated_by"],
        "updated_at": data["updated_at"],
    }

    if data.get("proof_payment") is True:
        payload["proof_payment_archive"] = data["proof_payment_archive"]
        payload["proof_payment_date"] = data["proof_payment_date"]
    elif data.get("proof_payment") is False:
        payload["proof_payment_archive"] = None
        payload["proof_payment_date"] = None

    if data.get("proof_retention") is True:
        payload["proof_retention_archive"] = data["proof_retention_archive"]
        payload["proof_retention_date"] = data["proof_retention_date"]
    elif data.get("proof_retention") is False:
        payload["proof_retention_archive"] = None
        payload["proof_retention_date"] = None

    if data.get("proof_extra") is True:
        payload["proof_extra_archive"] = data["proof_extra_archive"]
        payload["proof_extra_date"] = data["proof_extra_date"]
    elif data.get("proof_extra") is False:
        payload["proof_extra_archive"] = None
        payload["proof_extra_date"] = None

    print(payload)
    try:
        with SessionManager() as session_manager:
            payment_record_repository = PaymentRecordRepository(session_manager)
            payment_record_repository.update(payment_record_id, payload)
            return Ok({
                "message": "Payment updated successfully"
            })
    except Exception as e:
        logger.error(f"Error en sync_external_payment_record: {e}")
        return Err(f"{e}")

@register_action("billing-collect.payments-ext-payment-record-invoice.create.in")
def create_payment_record_invoice_from_external(data, context):
    logger.info("Creating payment record invoice from external payments %s", context["request_id"])
    payload = {
        "payment_record_invoice_id": uuid7(),
        "payment_record_id": data["payment_record_id"],
        "invoice_id": data["invoice_id"],
        "customer_id": data["customer_id"],
        "company_id": data["company_id"],
        "subsidiary_id": data["subsidiary_id"],
        "payment_date": data["payment_date"],
        "payment_invoice_relation_date": data["payment_invoice_relation_date"],
        "amount_related": data["amount_related"],
        "cat_conversion_type_id": data["cat_conversion_type_id"],
        "exchange_rate": data["exchange_rate"],
        "tax_id": data["tax_id"],
        "reference_bankfeed": data["reference_bankfeed"],
        "cat_moneda_sat_id": data["cat_moneda_sat_id"],
        "financial_expense": data["financial_expense"],
        "amount_total": data["amount_total"],
        "amount_tax": data["amount_tax"],
        "amount_retention": data["amount_retention"],
        "created_at": data["created_at"],
        "created_by": data["created_by"],
        "updated_by": data["updated_by"],
        "updated_at": data["updated_at"],
    }

    try:
        with SessionManager() as session_manager:
            payment_record_invoice_repository = PaymentRecordInvoiceRepository(session_manager)
            payment_record_invoice_repository.create(payload)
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
    
    payload = {
        "payment_record_id": data["payment_record_id"],
        "invoice_id": data["invoice_id"],
        "customer_id": data["customer_id"],
        "company_id": data["company_id"],
        "subsidiary_id": data["subsidiary_id"],
        "payment_date": data["payment_date"],
        "payment_invoice_relation_date": data["payment_invoice_relation_date"],
        "amount_related": data["amount_related"],
        "cat_conversion_type_id": data["cat_conversion_type_id"],
        "exchange_rate": data["exchange_rate"],
        "tax_id": data["tax_id"],
        "reference_bankfeed": data["reference_bankfeed"],
        "cat_moneda_sat_id": data["cat_moneda_sat_id"],
        "financial_expense": data["financial_expense"],
        "amount_total": data["amount_total"],
        "amount_tax": data["amount_tax"],
        "amount_retention": data["amount_retention"],
        "created_at": data["created_at"],
        "created_by": data["created_by"],
        "updated_by": data["updated_by"],
        "updated_at": data["updated_at"],
    }
    
    try:
        with SessionManager() as session_manager:
            payment_record_invoice_repository = PaymentRecordInvoiceRepository(session_manager)
            payment_record_invoice_repository.update(payment_record_invoice_id, payload)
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
                'updated_at': data.get("updated_at", pendulum.now(tz=TZ)),
            }
        
            repository = InvoiceRepository(Invoices, session_manager)
            repository.update_external_invoice(invoice_id, data)
            
            return Ok({
                "message": "Invoice updated successfully",
            })
        
    except Exception as e:
        logger.error(f"\nError at sync_invoices_external_portal action: {str(e)}, data: {data}\n")
        raise e