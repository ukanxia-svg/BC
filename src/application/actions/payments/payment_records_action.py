import logging

from decimal import Decimal
from datetime import datetime
from result import Err, Ok
from uuid_extensions import uuid7
from sqlmodel import select
import traceback
import json


from application.actions.custom_action import register_action
from application.events_manager import DOMAIN_EVENTS
from application.actions.payments.payment_record_notifications import generate_payment_record_notification
from infrastructure.utils.notification import new_get_struct_config_notification
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.companies.company import Company
from domain.entities.companies.subsidiary import Subsidiaries
from domain.repositories.base_repository import BaseRepository
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.repositories.companies.company import CompanyRepository
from domain.repositories.companies.subsidiary import SubsidiariesRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.payments.payment_record import PaymentRecordRepository
from domain.repositories.payments.payment_record_external_repository import PaymentRecordExternalRepository
from domain.entities.notification.notification_event import NotificationEvent
from domain.entities.notification.template_contents import TemplateContent
from domain.entities.notification.notification_configurations import NotificationConfig

from domain.utils.constants import TZ
from domain.utils.payload import make_payload_serializable
from domain.utils.replace_to_str import replace_to_str
from infrastructure.session_manager import SessionManager
from infrastructure.utils.payment_record_notifications_templates import build_payment_record_pending_proof_retention_notification_html
from utils.string_utils import human_join, format_currency, format_datetime
from utils.payment_records_notifications import pending_proof_retention_notification
from application.utils.payment_record_formatters import format_payment_records_for_notification
from application.utils.notification_processor import process_pending_proof_retention_notifications

logger = logging.getLogger(__name__)


@register_action("billing-collect.payment-record.create.in")
def create_payment_record_action(data, context):
    logger.info("Creating payment record %s", context["request_id"])
    payload = _build_payload(data, parse_date=False)

    try:
        with SessionManager() as session_manager:
            payment_repository = PaymentRecordRepository(session_manager)
            payment_repository.create(payload)

            serializable_payload = make_payload_serializable(payload)
            domain_events = DOMAIN_EVENTS[context["event"]][0]["data"] = serializable_payload

            try:
                logger.info("Entrando a bloque de notificación para payment record...")
                notifications = new_get_struct_config_notification(context["event"], session_manager.session)
                if not notifications:
                    logger.warning("No hay notificaciones configuradas para payment record.")
                else:
                    for item_notification in notifications:
                        if item_notification.get("name") == "application_payment_successfull":
                            generate_payment_record_notification(
                                serializable_payload,
                                item_notification,
                                session_manager.session,
                                context["event"],
                            )
                            logger.info("Notificación de payment record enviada correctamente.")
            except Exception as notify_error:
                logger.error(f"Error generando notificación para payment_record: {notify_error}")

        return Ok({
            "message": "Payment record created successfully",
            "domain_events": domain_events,
        })

    except Exception as e:
        logger.error(f"Error creating payment_record : {e}")
        return Err(f"Error creating payment_record in external db: {str(e)}")

@register_action("billing-collect.payment-record.update.in")
def update_payment_record_action(data, context):
    logger.info("Updating payment record %s", context["request_id"])
    payload = _build_payload_update(data)
    try:
        with SessionManager() as session_manager:
            payment_repository = PaymentRecordRepository(session_manager)
            payment_record = payment_repository.find(data["payment_record_id"])
            
            if not payment_record:
                return Err(f"Payment record with id {data['payment_record_id']} not found")
            
            payment_repository.update(data["payment_record_id"], payload)

    except Exception as e:
        logger.error(f"Error updating payment_record : {e}")
        raise RuntimeError(f"Failed to update payment record: {e}")
    
    try:
        payload["event"] = "billing-collect.payment-record.update.in"
        if "date_payment_record" in data:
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


def _build_payload_update(data):
    return {
        "payment_record_id": data["payment_record_id"],
        "object_status_id": data["object_status_id"],
        "customer_id": data["customer_id"],
        "company_id": data["company_id"],
    }


def _build_payload(data: dict, parse_date: bool = False) -> dict:
    payload = {}
    
    payload["payment_record_id"] = data["payment_record_id"]
    
    if parse_date:
        payload["date_payment_record"] = datetime.strptime(
            data["date_payment_record"], "%Y-%m-%dT%H:%M:%S.%fZ"
        )
    else:
        payload["date_payment_record"] = data["date_payment_record"]
    
    # Required fields
    for key in (
        "customer_id", "company_id", "subsidiary_id", "cat_moneda_sat_id",
        "cat_tax_id", "reference_bankfeed", "bank_account",
        "object_status_id", "cat_formapago_sat_id",
        "user_id", "created_at", "created_by",
        "updated_by", "updated_at"
    ):
        payload[key] = data[key]
    
    # Optional text fields (can be None)
    payload["reason_rejection"] = data.get("reason_rejection", None)
    payload["process_date"] = data.get("process_date", None)
    
    # Required amount fields
    for key in ("total_amount", "subtotal_amount"):
        payload[key] = Decimal(data[key])
    
    # Optional amount fields (with defaults)
    payload["tax_amount"] = Decimal(data.get("tax_amount", 0))
    payload["financial_expense"] = Decimal(data.get("financial_expense", 0))
    payload["retention"] = Decimal(data.get("retention", 0))
    
    # Boolean proof flags (with defaults)
    for key in ("proof_retention", "proof_payment", "proof_extra"):
        payload[key] = data.get(key, False)

    # Conditional proof metadata (only if proof flag is True)
    if payload["proof_payment"]:
        payload["proof_payment_archive"] = data.get("proof_payment_archive", None)
        payload["proof_payment_date"] = data.get("proof_payment_date", None)
    else:
        payload["proof_payment_archive"] = None
        payload["proof_payment_date"] = None
        
    if payload["proof_retention"]:
        payload["proof_retention_archive"] = data.get("proof_retention_archive", None)
        payload["proof_retention_date"] = data.get("proof_retention_date", None)
    else:
        payload["proof_retention_archive"] = None
        payload["proof_retention_date"] = None
        
    if payload["proof_extra"]:
        payload["proof_extra_archive"] = data.get("proof_extra_archive", None)
        payload["proof_extra_date"] = data.get("proof_extra_date", None)
    else:
        payload["proof_extra_archive"] = None
        payload["proof_extra_date"] = None

    return payload

@register_action("billing-collect.payment-record.created")
def payment_record_created_action(data, context):
    logger.info("Payment record created action %s", context["request_id"])
    
    payload = _build_payload(data, parse_date=False)
    payload.update({
        "event": "billing-collect.payment-record.create.in"
    })
    
    company_name = None
    customer_name = None
    customer_short_name = None
    subsidiary_name = None
    moneda_name = None
    forma_pago_sat_name = None
    tax_percentage = None
    
    with SessionManager() as session_manager:
        company_repository = CompanyRepository(Company, session_manager)
        company = company_repository.find_by_id(data["company_id"])
            
        if company:
            company_name = company.name
        
        customer_repository = CustomerRepository(session_manager)
        customer = customer_repository.get_customer_by_id(data["customer_id"])
        
        if customer:
            customer_name = customer.name
            customer_short_name = customer.short_name
                    
        subsidiary_repository = SubsidiariesRepository(Subsidiaries, session_manager)
        subsidiary = subsidiary_repository.find_by_id(data["subsidiary_id"])
        
        if subsidiary:
            subsidiary_name = subsidiary.name
        
        moneda_repository = BaseRepository(CatMonedaSat, session_manager.session)
        moneda = moneda_repository.get_by_id(data["cat_moneda_sat_id"], "cat_moneda_sat_id")
        
        if moneda:
            moneda_name = moneda.short_name
        
        formapago_repository = BaseRepository(CatFormaPagoSat, session_manager.session)
        forma_pago_sat = formapago_repository.get_by_id(data["cat_formapago_sat_id"], "cat_formapago_sat_id")
        
        if forma_pago_sat:
            forma_pago_sat_name = forma_pago_sat.name
            
        tax_repository = CatTaxesRepository(CatTaxes, session_manager)
        tax = tax_repository.get_tax_number(data["cat_tax_id"])
            
        if tax:
            tax_percentage = tax.tax_percentage
    
    try:
        payment_record_ext_repository = PaymentRecordExternalRepository()
        date_payment_prefix = data["date_payment_record"].split("T")[0]
        
        payload["event"] = "billing-collect.payment-record.create.in"
        payload["date_paymentid"] = f"{date_payment_prefix}-{data['payment_record_id']}"
        payload["company_name"] = company_name
        payload["customer_short_name"] = customer_short_name
        payload["name"] = customer_name
        payload["subsidiary_name"] = subsidiary_name
        payload["moneda"] = moneda_name
        payload["formapago_sat"] = forma_pago_sat_name
        payload["iva_tax_percentage"] = tax_percentage
                
        payment_record_ext_repository.insert(payload)
        
        return Ok({
            "message": "Payment record created in external db successfully"
        })
    
    except Exception as e:
        logger.error(f"Error creating payment_record in external db: {e}")
        return Err(f"Error creating payment_record in external db: {str(e)}")


@register_action("billing-collect.pending-proof-retention.notify.in")
def task_pending_proof_retention_notify_action(data, context):
    logger.info("Pending proof retention notify action %s", context["request_id"])
    
    payment_records = data.get('payment_records', [])
    format_payment_records_for_notification(payment_records)
    
    try:
        with SessionManager() as session_manager:
            process_pending_proof_retention_notifications(
                data,
                context["event"],
                session_manager.session
            )
    except Exception as notify_error:
        logger.error(f"Error generando notificación para pending proof retention: {notify_error}")
        return Err(f"Error processing notification: {str(notify_error)}")

    return Ok({
        "message": "Pending proof retention notification processed successfully"
    })

