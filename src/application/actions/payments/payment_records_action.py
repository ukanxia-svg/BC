import logging

from decimal import Decimal
from datetime import datetime
from result import Err, Ok

from application.actions.custom_action import register_action
from domain.repositories.payments.payment_record import PaymentRecordRepository
from domain.repositories.payments.payment_record_external_repository import PaymentRecordExternalRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("billing-collect.payment-record.create.in")
def create_payment_record_action(data, context):
    logger.info("Creating payment record %s", context["request_id"])
    payload = _build_payload(data, parse_date=False)
    payload.update({
        "event": "billing-collect.payment-record.create.in",
        "payment_record_id": data["payment_record_id"],
    })

    try:
        with SessionManager() as session_manager:
            payment_repository = PaymentRecordRepository(session_manager)
            payment_repository.create(payload)

    except Exception as e:
        logger.error(f"Error creating payment_record : {e}")
        return Err(f"Error updating payment_record in external db: {str(e)}")
    
    try:
        payment_record_ext_repository = PaymentRecordExternalRepository()
        date_payment_prefix = data["date_payment_record"].split("T")[0]
        
        payload["date_paymentid"] = f"{date_payment_prefix}-{data['payment_record_id']}"
        
        payment_record_ext_repository.insert(payload)
    
    except Exception as e:
        logger.error(f"Error creating payment_record in external db: {e}")
        return Err(f"Error creating payment_record in external db: {str(e)}")
    
    return Ok({
        "message": "Payment created successfully"
    })

@register_action("billing-collect.payment-record.update.in")
def update_payment_record_action(data, context):
    logger.info("Updating payment record %s", context["request_id"])
    payload = _build_payload(data, parse_date=True)
    
    try:
        with SessionManager() as session_manager:
            payment_repository = PaymentRecordRepository(session_manager)
            payment_record = payment_repository.find(data["payment_record_id"])
            
            if not payment_record:
                return Err(f"Payment record with id {data['payment_record_id']} not found")
            
            payment_repository.update(data["payment_record_id"], payload)

    except Exception as e:
        logger.error(f"Error updating payment_record : {e}")
        raise Exception(f"{e}")
    
    try:
        payload["event"] = "billing-collect.payment-record.update.in"
        date_payment_prefix = data["date_payment_record"].split("T")[0]    
        data["date_paymentid"] = f"{date_payment_prefix}-{data['payment_record_id']}"
        payment_record_ext_repository = PaymentRecordExternalRepository()
        key = {
            "customer_id": data["customer_id"],
            "date_paymentid": data["date_paymentid"],
        }
        payment_record_ext_repository.update(key, payload)
    
    except Exception as e:
        logger.error(f"Error updating payment_record in external db: {e}")
        return Err(f"Error updating payment_record in external db: {str(e)}")
    
    return Ok({
        "message": "Payment updated successfully"
    })

def _build_payload(data: dict, parse_date: bool = False) -> dict:
    payload = {}
    if parse_date:
        payload["date_payment_record"] = datetime.strptime(
            data["date_payment_record"], "%Y-%m-%dT%H:%M:%S.%fZ"
        )
    else:
        payload["date_payment_record"] = data["date_payment_record"]
    for key in (
        "customer_id", "company_id", "subsidiary_id", "cat_moneda_sat_id",
        "cat_tax_id", "reference_bankfeed", "bank_account",
        "object_status_id", "cat_formapago_sat_id",
        "user_id", "reason_rejection",
        "process_date", "created_at", "created_by",
        "updated_by", "updated_at"
    ):
        payload[key] = data[key]
    for key in ("total_amount", "subtotal_amount", "tax_amount", "financial_expense", "retention"):
        payload[key] = Decimal(data[key])
    for key in ("proof_retention", "proof_payment", "proof_extra"):
        payload[key] = data.get(key, False)

    if payload["proof_payment"]:
        payload["proof_payment_archive"] = data.get("proof_payment_archive")
        payload["proof_payment_date"]    = data.get("proof_payment_date")
    if payload["proof_retention"]:
        payload["proof_retention_archive"] = data.get("proof_retention_archive")
        payload["proof_retention_date"]    = data.get("proof_retention_date")
    if payload["proof_extra"]:
        payload["proof_extra_archive"] = data.get("proof_extra_archive")
        payload["proof_extra_date"]    = data.get("proof_extra_date")

    return payload
