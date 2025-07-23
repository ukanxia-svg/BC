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
from application.actions.notifications.notificactions import send_notification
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
                notifications = get_notification_payment_record(session_manager.session)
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
    
    payload["payment_record_id"] = data["payment_record_id"]
    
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



def get_notification_payment_record(session):
    try:
        logger.info("Entrando a get_notification_payment_record...")  
        notifications_struct = []

        notification_event_results = select(NotificationEvent).where(
            NotificationEvent.event == "billing-collect.payment-record.create.in"
        )
        notification_event_results = session.exec(notification_event_results).all()

        config = select(NotificationConfig).where(NotificationConfig.config_id == notification_event_results[0].config_id)
        config = session.exec(config).first()

        template_contents = select(TemplateContent).where(TemplateContent.template_id == config.template_id)
        template_contents = session.exec(template_contents).all()

        content_list = []

        content_list.append({
            "notification_content_id": uuid7(),
            "template_content_id": template_contents[0].template_content_id,
            "key": template_contents[0].key
        })

        notifications_struct.append({
            "name": notification_event_results[0].name,
            "notification_id": '',
            "domain_id": str(config.domain_id),
            "distribution_list_id": str(config.distribution_list_id),
            "account_id": str(config.account_id),
            "template_id": str(config.template_id),
            "content": content_list
        })
        logger.info("obteniendo notifications_struct...") 
        logger.info(notifications_struct)  
        return notifications_struct

    except Exception as e:
        logger.error(f"get_notification_payment_record: {e}")
        return []


def generate_payment_record_table_html(payment_data):
    html = """
    <table border="1" style="border-collapse: collapse; width: 100%; font-size: 12px;">
        <thead>
            <tr>
                <th>Folio</th>
                <th>Cliente</th>
                <th>Fecha</th>
                <th>Monto</th>
                <th>Moneda</th>
                <th>Referencia</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td>{folio}</td>
                <td>{customer_name}</td>
                <td>{date}</td>
                <td>{amount}</td>
                <td>{currency}</td>
                <td>{reference}</td>
            </tr>
        </tbody>
    </table>
    """.format(
        folio=payment_data.get("serial_number", "---"),
        customer_name=payment_data.get("customer_name", "---"),
        date=payment_data.get("date", "---"),
        amount=f"{payment_data.get('amount', 0):,.2f}",
        currency=payment_data.get("currency", "---"),
        reference=payment_data.get("reference_bankfeed", "---"),
    )
    return html


def generate_payment_record_notification(payment_data, structure, session, event):
    try:
        logger.info("Generando notificación para Payment Record")
        import copy
        new_structure = copy.deepcopy(structure)

        html_table = generate_payment_record_table_html(payment_data)

        del new_structure["name"]
        new_structure["notification_id"] = str(uuid7())

        new_structure["sent_message"] = "Se ha creado un nuevo pago"

        data_map = {
            "folio": payment_data.get("serial_number", "---"),
            "customer_name": payment_data.get("customer_name", "---"),
            "amount": f"{payment_data.get('total_amount', 0):,.2f}",
            "date": str(payment_data.get("date_payment_record", "---")),
            "reference": payment_data.get("reference_bankfeed", "---"),
            "currency": payment_data.get("currency", "---"),
            "payment_html": html_table,
        }

        for i, item in enumerate(new_structure.get("content", [])):
            key = item.get("key")
            if key:
                item["value"] = data_map.get(key, "---")
            item.pop("key", None)

        payload = {"notification_data": replace_to_str(new_structure)}

        if not payload["notification_data"]:
            logger.error("replace_to_str devolvió None, no se enviará notificación.")
            return

        logger.info(f"Payload enviado a notificaciones:\n{json.dumps(payload, indent=2)}")
        result = send_notification(payload, event)
        logger.info(f"Resultado del envío: {result}")

    except Exception as e:
        logger.critical(f"Error en generate_payment_record_notification: {e}")
        logger.error(traceback.format_exc())

