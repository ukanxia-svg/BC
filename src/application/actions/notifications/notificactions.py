import logging
from result import Ok, Err
from application.actions.custom_action import register_action
from infrastructure.utils.notification import (
    notification_configuration_action,
    send_notification
)
from domain.utils.response_message import ErrorMessage

logger = logging.getLogger(__name__)

@register_action("notifications.configuration.created")
def notification_configuration_create(data, context):
    try:
        return notification_configuration_action(data, context)
            
    except Exception as e:
        logger.error(f"{context['event']}: {e}")
        return Err(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")

@register_action("notifications.configuration.updated")
def notification_configuration_update(data, context):
    try:
        return notification_configuration_action(data, context)
    
    except Exception as e:
        logger.error(f"{context['event']}: {e}")
        return Err(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")