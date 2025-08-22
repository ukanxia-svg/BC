import logging

from result import Err, Ok

from application.actions.custom_action import register_action
from domain.repositories.payments.payment_record_invoice import PaymentRecordInvoiceRepository
from domain.repositories.payments.payment_record_invoice_external_repository import PaymentRecordInvoiceExternalRepository
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("billing-collect.payment-record-invoice.create.in")
def create_payment_record_action(data, context):
    logger.info("Creating payment record invoice %s", context["request_id"])
    payload = {
        "payment_record_invoice_id": data.get("payment_record_invoice_id"),
        "payment_record_id": data.get("payment_record_id"),
        "invoice_id": data.get("invoice_id"),
        "customer_id": data.get("customer_id"),
        "company_id": data.get("company_id"),
        "subsidiary_id": data.get("subsidiary_id"),
        "payment_date": data.get("payment_date"),
        "payment_invoice_relation_date": data.get("payment_invoice_relation_date"),
        "amount_related": data.get("amount_related"),
        "cat_conversion_type_id": data.get("cat_conversion_type_id"),
        "exchange_rate": data.get("exchange_rate"),
        "tax_id": data.get("tax_id"),
        "reference_bankfeed": data.get("reference_bankfeed"),
        "cat_moneda_sat_id": data.get("cat_moneda_sat_id"),
        "financial_expense": data.get("financial_expense"),
        "amount_total": data.get("amount_total"),
        "amount_tax": data.get("amount_tax"),
        "amount_retention": data.get("amount_retention"),
        "created_by": data.get("created_by"),
        "updated_by": data.get("updated_by"),
        "created_at": data.get("created_at"),
        "updated_at": data.get("updated_at"),
    }

    try:
        with SessionManager() as session_manager:
            payment_repository = PaymentRecordInvoiceRepository(session_manager)
            payment_repository.create(payload)

    except Exception as e:
        logger.error(f"Error creating payment_record_invoice : {e}")
        return Err(f"Error creating payment_record_invoice {e}")
    
    try:
        payment_record_ext_repository = PaymentRecordInvoiceExternalRepository()
        payload["event"] = "billing-collect.payment-record-invoice.create.in"
        result = payment_record_ext_repository.insert(payload)
        logger.info(f"External repository insert result: {result}")
    
    except Exception as e:
        logger.error(f"Error creating payment_record_invoice in external db: {e}")        
        return Err(f"Error creating payment_record_invoice in external db: {str(e)}")
    
    return Ok({
        "message": "Payment record invoice created successfully"
    })

@register_action("billing-collect.payment-record-invoice.update.in")
def update_payment_record_action(data, context):
    logger.info("Updating payment record invoice %s", context["request_id"])
    payment_record_invoice_id = data.get("payment_record_invoice_id")
    payload = {
        "customer_id": data.get("customer_id"),
        "company_id": data.get("company_id"),
        "subsidiary_id": data.get("subsidiary_id"),
        "payment_date": data.get("payment_date"),
        "payment_invoice_relation_date": data.get("payment_invoice_relation_date"),
        "amount_related": data.get("amount_related"),
        "cat_conversion_type_id": data.get("cat_conversion_type_id"),
        "exchange_rate": data.get("exchange_rate"),
        "tax_id": data.get("tax_id"),
        "reference_bankfeed": data.get("reference_bankfeed"),
        "cat_moneda_sat_id": data.get("cat_moneda_sat_id"),
        "financial_expense": data.get("financial_expense"),
        "amount_total": data.get("amount_total"),
        "amount_tax": data.get("amount_tax"),
        "amount_retention": data.get("amount_retention"),
        "created_by": data.get("created_by"),
        "updated_by": data.get("updated_by"),
        "created_at": data.get("created_at"),
        "updated_at": data.get("updated_at"),
    }

    try:
        with SessionManager() as session_manager:
            payment_repository = PaymentRecordInvoiceRepository(session_manager)
            payment_repository.update(payment_record_invoice_id, {
                **payload,
                "payment_record_id": data["payment_record_id"],
                "invoice_id": data["invoice_id"],
            })

    except Exception as e:
        logger.error(f"Error updating payment_record_invoice : {e}")
        return Err(f"Error updating payment_record_invoice: {e}")
    
    try:
        payment_record_ext_repository = PaymentRecordInvoiceExternalRepository()
        key = {
            "payment_record_id": data["payment_record_id"],
            "invoice_id": data["invoice_id"],
        }
        payment_record_ext_repository.update(key, {
            "event": "billing-collect.payment-record-invoice.update.in",
            **payload
        })
    
    except Exception as e:
        logger.error(f"Error updating payment_record_invoice in external db: {e}")
        return Err(f"Error updating payment_record_invoice in external db: {str(e)}")        
    
    return Ok({
        "message": "Payment record invoice updated successfully"
    })