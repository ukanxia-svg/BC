import logging
from application.actions.high_level_functions import Ok
from application.actions.payments.payment_records_action import make_payload_serializable
from application.actions.payments_ext.payments_ext_action import register_action
from infrastructure.session_manager import SessionManager
from result import Err, Ok

from uuid import uuid4

from application.events_manager import DOMAIN_EVENTS

logger = logging.getLogger(__name__)


@register_action("billing-collect.payment-record.notify.in")
def payment_record_notify_in(data, context):
    logger.info("Triggered billing-collect.payment-record.notify.in")
    logger.info(f"Data received for notification: {data}")

    try:
        DOMAIN_EVENTS[context["event"]][0]["data"] = {"notification_data": data}

        return Ok({
            "message": "Payment record created successfully",
            "domain_events": data,
        })

    except Exception as e:
        logger.error(f"Error in payment_record_notify_in: {e}")
        return Err(f"Error in payment_record_notify_in: {str(e)}")







