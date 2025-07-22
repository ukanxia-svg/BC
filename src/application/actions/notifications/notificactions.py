import logging
from sqlmodel import select
from uuid_extensions import uuid7
import pendulum
from result import Ok, Err
from application.actions.custom_action import register_action
from application.events_manager import DOMAIN_EVENTS
from domain.entities.notification.notification_config_content import NotificationConfigContent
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
            BaseRepository(TemplateContent, session).delete_by(template_id=template_id)

            if contents:
                
                for item_template in contents:
                    new_template = TemplateContent(
                        template_content_id=item_template.get("template_content_id"),
                        template_id=str(template_id or ""),
                        key=item_template.get("key"),
                        value=item_template.get("value"),
                        created_by=email,
                        updated_by=email,
                        created_at=pendulum.now(tz=TZ),
                        updated_at=pendulum.now(tz=TZ),
                    )
                    
                    BaseRepository(TemplateContent, session).add(new_template)
                    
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
                notification_config_results = BaseRepository(NotificationConfigContent, session).get_by_id(item_notification_event.config_id, 'config_id')
                if notification_config_results:
                    template_content_result = BaseRepository(TemplateContent, session).find_by(template_content_id = notification_config_results.template_content_id)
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
                                'template_id': template_content_result.template_id,
                                'content': template_content
                            }
                        )
                    return struct_notification
        
        return struct_notification
                    
    except Exception as e:
        logger.error(f"get_struct_config_notification: {e}")
        return Err(f"get_struct_config_notification: {e}")    

def build_notification_payload(session_manager, context):
    session = session_manager.session

    notification_event_results = BaseRepository(NotificationEvent, session).find_by(event=context["event"])
    if not notification_event_results:
        raise Exception("No notification_event found")

    item_notification_event = notification_event_results[0]

    notification_config = BaseRepository(NotificationConfig, session).get_by_id(
        item_notification_event.config_id, 'config_id'
    )
    if not notification_config:
        raise Exception("No notification_config found")

    template_content_results = BaseRepository(TemplateContent, session).find_by(
        template_id=notification_config.template_id
    )
    if not template_content_results:
        raise Exception("No template_content found")

    content_list = []
    for item in template_content_results:
        content_list.append({
            "notification_content_id": str(uuid7()),
            "template_content_id": str(item.template_content_id), 
            "value": "Payment exitoso"
        })

    notification_payload = {
        "notification_id": str(uuid7()),
        "domain_id": str(notification_config.domain_id),
        "account_id": str(notification_config.account_id),
        "distribution_list_id": str(notification_config.distribution_list_id),
        "template_id": str(notification_config.template_id),
        "sent_message": "Payment exitoso",
        "content": content_list
    }

    return notification_payload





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

        notification_event_results = select(NotificationEvent).where(
            NotificationEvent.event == "billing-collect.notification-identified-payments.create.in"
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

        return notifications_struct

    except Exception as e:
        logger.error(f"get_notification_portal_payments_invoices: {e}")
        return Err(f"get_notification_portal_payments_invoices: {e}")
