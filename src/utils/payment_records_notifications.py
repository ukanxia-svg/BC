import logging
import json

from copy import deepcopy
from uuid_extensions import uuid7

from domain.utils.replace_to_str import replace_to_str
from infrastructure.utils.notification import send_notification
from infrastructure.utils.payment_record_notifications_templates import build_payment_record_pending_proof_retention_notification_html
from utils.string_utils import format_currency

logger = logging.getLogger(__name__)

def _generate_html_content(data):
    """Generates the HTML content for the notification."""
    return build_payment_record_pending_proof_retention_notification_html({
        'name': data.get('name'),
        'payment_records': data.get('payment_records', []),
        'payment_records_count': str(len(data.get('payment_records', []))),
        'payment_records_total_amount': format_currency(data.get('payment_records_total_amount', 0)),
        'invoices': data.get('invoices', []),
    })


def _prepare_notification_structure(structure, html_content):
    """Prepares the notification structure with the HTML content."""
    new_structure = deepcopy(structure)
    new_structure.pop('name', None)
    new_structure['notification_id'] = str(uuid7())
    new_structure['content'][0]['value'] = html_content
    del new_structure['content'][0]['key']
    return new_structure


def _create_notification_payload(structure):
    """Creates the payload for sending notification."""
    payload = {'notification_data': replace_to_str(structure)}
    
    if not payload["notification_data"]:
        logger.error("replace_to_str returned None, notification will not be sent.")
        return None
    
    return payload


def _send_notification_payload(payload, event):
    """Sends the notification payload."""
    logger.info(f"Payload sent to notifications:\n{json.dumps(payload, indent=2)}")
    result = send_notification(payload, event)
    logger.info(f"Send result: {result}")
    return result


def pending_proof_retention_notification(data, structure, event):
    """Trigger function to send pending proof retention notifications."""
    
    logger.info("Starting pending_proof_retention_notification process...")
    logger.info(f"Event: {event}")
    logger.info(f"Data: {data}")
    logger.info(f"Structure: {structure}")

    try:
        html_content = _generate_html_content(data)
        notification_structure = _prepare_notification_structure(structure, html_content)
        payload = _create_notification_payload(notification_structure)
        
        if not payload:
            return False
        
        _send_notification_payload(payload, event)
        return True
        
    except Exception as e:
        logger.error(f"Error en pending_proof_retention_notification: {e}")
        return False
