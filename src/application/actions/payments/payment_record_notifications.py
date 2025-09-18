import logging

from decimal import Decimal
from datetime import datetime
from uuid_extensions import uuid7
from sqlmodel import select
import traceback
import json


from application.actions.notifications.notificactions import send_notification
from domain.entities.notification.notification_event import NotificationEvent
from domain.entities.notification.template_contents import TemplateContent
from domain.entities.notification.notification_configurations import NotificationConfig
from domain.entities.notification.notification_config_account import NotificationConfigAccount

from domain.utils.replace_to_str import replace_to_str
from infrastructure.session_manager import SessionManager


logger = logging.getLogger(__name__)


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
            "folio": payment_data.get("payment_record_id", "---"), 
            "customer_id": payment_data.get("customer_id", "---"),
            "company_id": payment_data.get("company_id", "---"),
            "amount": f"{payment_data.get('total_amount', 0):,.2f}",
            "date": str(payment_data.get("date_payment_record", "---")),
            "reference": payment_data.get("reference_bankfeed", "---"),
            "msj": html_table,
        }


        for i, item in enumerate(new_structure.get("content", [])):
            key = item.get("key")
            logger.info(f"Reemplazando key '{key}' con: {data_map.get(key, '---')}")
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

