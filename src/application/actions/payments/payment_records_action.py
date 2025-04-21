from datetime import datetime
import decimal
import logging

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
    payment_record_id = data["payment_record_id"]
    date_payment = data["date_payment_record"]
    payload = {
        "event": "billing-collect.payment-record.create.in",
        "payment_record_id": payment_record_id,
        "date_payment_record": date_payment,
        "customer_id": data["customer_id"],
        "company_id": data["company_id"],
        "subsidiary_id": data["subsidiary_id"],
        "cat_moneda_sat_id": data["cat_moneda_sat_id"],
        "total_amount": decimal.Decimal(data["total_amount"]),
        "subtotal_amount": decimal.Decimal(data["subtotal_amount"]),
        "cat_tax_id": data["cat_tax_id"],
        "tax_amount": decimal.Decimal(data["tax_amount"]),
        "financial_expense": decimal.Decimal(data["financial_expense"]),
        "retention": decimal.Decimal(data["retention"]),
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

    try:
        with SessionManager() as session_manager:
            payment_repository = PaymentRecordRepository(session_manager)
            payment_repository.create(payload)

    except Exception as e:
        logger.error(f"Error creating payment_record : {e}")
        raise Exception(f"{e}")
    
    try:
        payment_record_ext_repository = PaymentRecordExternalRepository()
        date_payment_prefix = data["date_payment_record"].split("T")[0]
        
        payload["date_paymentid"] = f"{date_payment_prefix}-{payment_record_id}"
        
        
        payment_record_ext_repository.insert(payload)
    
    except Exception as e:
        logger.error(f"Error creating payment_record in external db: {e}")
        
        try:
            with SessionManager() as session_manager:
                payment_repository = PaymentRecordRepository(session_manager)
                payment_repository.delete(data["payment_record_id"])
                logger.info(f"Rolled back payment_record with ID {payload['payment_record_id']} from main repository")
        except Exception as rollback_error:
            logger.error(f"Error during rollback: {rollback_error}")
            raise Exception(f"Error during rollback: {rollback_error}")
        
        raise Exception(f"{e}")
    
    return Ok({
        "message": "Payment created successfully"
    })

@register_action("billing-collect.payment-record.update.in")
def update_payment_record_action(data, context):
    logger.info("Updating payment record %s", context["request_id"])
    payload = {
        "event": "billing-collect.payment-record.update.in",
        "date_payment_record": datetime.strptime(data["date_payment_record"], "%Y-%m-%dT%H:%M:%S.%fZ"),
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
        "updated_at": data["updated_at"]
    }

    try:
        with SessionManager() as session_manager:
            payment_repository = PaymentRecordRepository(session_manager)
            payment_repository.update(data["payment_record_id"], payload)

    except Exception as e:
        logger.error(f"Error updating payment_record : {e}")
        raise Exception(f"{e}")
    
    try:
        payment_record_ext_repository = PaymentRecordExternalRepository()
        payment_record_ext_repository.update(data["payment_record_id"], payload)
    
    except Exception as e:
        logger.error(f"Error updating payment_record in external db: {e}")
        
        try:
            with SessionManager() as session_manager:
                payment_repository = PaymentRecordRepository(session_manager)
                payment_repository.delete(data["payment_record_id"])
                logger.info(f"Rolled back payment_record with ID {payload['payment_record_id']} from main repository")
                
                raise Err(f"Error during rollback: {rollback_error}")
        except Exception as rollback_error:
            logger.error(f"Error during rollback: {rollback_error}")
            raise Exception(f"Error during rollback: {rollback_error}")
        raise Exception(f"{e}")
    
    return Ok({
        "message": "Payment updated successfully"
    })