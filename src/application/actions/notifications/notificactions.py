import logging
from uuid_extensions import uuid7
import pendulum
from result import Ok, Err
from application.actions.custom_action import register_action
from application.events_manager import DOMAIN_EVENTS
from domain.entities.notification.notification_configurations import NotificationConfig
from domain.entities.notification.notification_event import NotificationEvent
from domain.entities.notification.template_contents import TemplateContent
from domain.repositories.base_repository import BaseRepository
from domain.utils.constants import DOMAIN_BILLING_UUID, TZ
from domain.utils.response_message import ErrorMessage, OkMessage
from infrastructure.session_manager import SessionManager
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
    

def notification_configuration_action(data, context):
    try:
        email = context["email"]
        notification_config_data = data.get("notification_config", {})
        services_config = notification_config_data.get("services_config", [])

        if not notification_config_data or not services_config:
            logger.error(f"notification_configuration_create: {ErrorMessage.DATA_NECESSARY.value}")
            return Err(ErrorMessage.DATA_NECESSARY.value)
        
        if notification_config_data.get("domain_id") != DOMAIN_BILLING_UUID:
            logger.error(f"notification_configuration_create: {ErrorMessage.DATA_NECESSARY.value} NO DOMAIN_BILLING_UUID")
            return Err(ErrorMessage.DATA_NECESSARY.value)
        
        with SessionManager() as session_manager:
            session = session_manager.session

            template_id = services_config[0].get("template_id")
            account_id = services_config[0].get("service_account_id")

            notification_config = NotificationConfig(**notification_config_data)
            exist_notification_config = BaseRepository(NotificationConfig, session).get_by_id(notification_config.config_id, 'config_id')
            if exist_notification_config:
                exist_notification_config.domain_id = notification_config.domain_id
                exist_notification_config.workflow_name = notification_config.workflow_name
                exist_notification_config.object_status_id = notification_config.object_status_id
                exist_notification_config.description = notification_config.description
                exist_notification_config.distribution_list_id = notification_config.distribution_list_id
                exist_notification_config.template_id = template_id
                exist_notification_config.account_id = account_id
                exist_notification_config.updated_by = email
                exist_notification_config.updated_at = pendulum.DateTime.now(TZ)
                BaseRepository(NotificationConfig, session).update(exist_notification_config)
            else:
                notification_config.template_id = template_id
                notification_config.account_id = account_id
                notification_config.created_by = notification_config.updated_by = email
                BaseRepository(NotificationConfig, session).add(notification_config)

            notification_template_data = services_config[0]  
            contents = notification_template_data.get("contents", [])
            if contents: 
                for item_template in contents:
                    template_content_id = item_template.get("template_content_id")
                    exist_template = BaseRepository(TemplateContent, session).get_by_id(template_content_id, 'template_content_id')
                    
                    if exist_template:
                        exist_template.template_id = str(template_id or "")
                        exist_template.key = item_template.get("key")
                        exist_template.value = item_template.get("value")
                        exist_template.updated_at = pendulum.now(tz=TZ)
                        exist_template.updated_by = email
                    else:
                        exist_template.template_id = str(template_id or "")
                        exist_template.key = item_template.get("key")
                        exist_template.value = item_template.get("value")
                        exist_template.created_by = email
                        
                    BaseRepository(TemplateContent, session).add(exist_template)
                    
            return Ok(OkMessage.SUCCESSFUL_OPERATION.value)
    
    except Exception as e:
        logger.error(f"{context['event']}: {e}")
        return Err(f"{ErrorMessage.UNEXPECTED_ERROR.value}, {e}")



def get_struct_config_notification(event, session):
    try:
        struct_notification = []

        if isinstance(session, SessionManager):
            session = session.session

        notification_event_results =  BaseRepository(NotificationEvent, session).find_by(event = event)
        if notification_event_results:
            for item_notification_event in notification_event_results:
                notification_config_results = BaseRepository(NotificationConfig, session).get_by_id(item_notification_event.config_id, 'config_id')
                if notification_config_results:
                    template_content_result = BaseRepository(TemplateContent, session).find_by(template_id = notification_config_results.template_id)
                    if template_content_result:
                        template_content =[]
                        for item_template_content_result in template_content_result:
                            template_content.append(
                                {                                    
                                    'notification_content_id': uuid7(),
                                    'template_content_id': item_template_content_result.template_content_id,
                                    'key': item_template_content_result.key
                                }
                            )
                        
                        struct_notification.append(
                            {
                                'name': item_notification_event.name,
                                'notification_id': '',
                                'domain_id': notification_config_results.domain_id,
                                'distribution_list_id': notification_config_results.distribution_list_id,
                                'account_id': notification_config_results.account_id,
                                'template_id': notification_config_results.template_id,
                                'content': template_content
                            }
                        )
                    return struct_notification
        
        return struct_notification
                    
    except Exception as e:
        logger.error(f"get_struct_config_notification: {e}")
        return Err(f"get_struct_config_notification: {e}")
    
def send_notification(structure_notification, event):
    try:
        logger.info('-------------------')
        logger.info(f"{event} \n {structure_notification}")

        DOMAIN_EVENTS[event].append(
            {
                'event': 'notifications.notification.send.in',
                'data': structure_notification
            }
        )

    except Exception as e:
        logger.error(f"send_notification: {e}")
        return Err(f"{ErrorMessage.UNEXPECTED_ERROR}: {e}")
    
    
def get_notification_portal_payments_invoices(session):
    try:
        notifications_struct = []

        if isinstance(session, SessionManager):
            session = session.session

        notification_event_results = BaseRepository(NotificationEvent, session).search(
            "billing-collect.notification-identified-payments.create.in", "event"
        )

        for event in notification_event_results:
            if event.name != "application_portal_payments_invoices":
                continue 

            config = BaseRepository(NotificationConfig, session).get_by_id(event.config_id, "config_id")
            if not config:
                continue

            template_contents = BaseRepository(TemplateContent, session).search(config.template_id, "template_id")

            content_list = []
            for template in template_contents:
                content_list.append({
                    "notification_content_id": uuid7(),
                    "template_content_id": template.template_content_id,
                    "key": template.key
                })

            notifications_struct.append({
                "name": event.name,
                "notification_id": '',
                "domain_id": config.domain_id,
                "distribution_list_id": config.distribution_list_id,
                "account_id": config.account_id,
                "template_id": config.template_id,
                "content": content_list
            })

        return notifications_struct

    except Exception as e:
        logger.error(f"get_notification_portal_payments_invoices: {e}")
        return Err(f"get_notification_portal_payments_invoices: {e}")
