import logging
from domain.utils.status_enums import TemplateContentType
from sqlmodel import select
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

            repo_config = BaseRepository(NotificationConfig, session)
            repo_config_account = BaseRepository(NotificationConfigAccount, session)

            notification_config = NotificationConfig(**notification_config_data)
            if exist_notification_config:
                exist_notification_config.domain_id = notification_config.domain_id
                exist_notification_config.workflow_name = notification_config.workflow_name
                exist_notification_config.object_status_id = notification_config.object_status_id
                exist_notification_config.description = notification_config.description
                exist_notification_config.distribution_list_id = notification_config.distribution_list_id
                exist_notification_config.updated_by = email
                exist_notification_config.updated_at = pendulum.DateTime.now(TZ)
                BaseRepository(NotificationConfig, session).update(exist_notification_config)
            else:
                notification_config.created_by = notification_config.updated_by = email
                BaseRepository(NotificationConfig, session).add(notification_config)

            repo_config_account.delete_by(config_id=notification_config.config_id)

          
            for item in services_config:
                template_id = item.get("template_id")
                account_id = item.get("service_account_id")

                if template_id and account_id:
                    config_account = NotificationConfigAccount(
                        config_id=notification_config.config_id,
                        account_id=account_id,
                        template_id=template_id,
                        created_by=email,
                        updated_by=email,
                        created_at=pendulum.now(tz=TZ),
                        updated_at=pendulum.now(tz=TZ),
                    )
                    repo_config_account.add(config_account)
                    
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
            notification_config = BaseRepository(NotificationConfig, session).get_by_id(
                item_notification_event.config_id, "config_id"
            )
            if not notification_config:
                continue

            config_accounts = BaseRepository(NotificationConfigAccount, session).find_by(
                config_id=item_notification_event.config_id
            )
            if not config_accounts:
                continue

            for account_relation in config_accounts:
                template_id = account_relation.template_id
                account_id = account_relation.account_id

                template_contents = BaseRepository(TemplateContent, session).find_by(
                    template_id=template_id,
                    object_type_id=TemplateContentType.DINAMICO.value
                )
                if not template_contents:
                    continue

                content_list = []
                for item in template_contents:
                    content_list.append({
                        'notification_content_id': uuid7(),
                        'template_content_id': item.template_content_id,
                        'key': item.key,
                        'value': item.value
                    })

                struct_notification.append({
                    'name': item_notification_event.name,
                    'notification_id': '',
                    'domain_id': notification_config.cat_domain_id,
                    'distribution_list_id': notification_config.distribution_list_id,
                    'account_id': account_id,
                    'template_id': template_id,
                    'content': content_list
        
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


        notification_event_results = session.exec(
            select(NotificationEvent).where(
                NotificationEvent.event == "billing-collect.notification-identified-payments.create.in"
            )
        ).all()

        if not notification_event_results:
            return notifications_struct

        event = notification_event_results[0]
        config_id = event.config_id

        content_list.append({
            "notification_content_id": uuid7(),
            "template_content_id": template_contents[0].template_content_id,
            "key": template_contents[0].key
        })

        config_accounts = session.exec(
            select(NotificationConfigAccount).where(NotificationConfigAccount.config_id == config_id)
        ).all()
        if not config_accounts:
            return notifications_struct

        for config_account in config_accounts:
            template_id = config_account.template_id
            account_id = config_account.account_id

          
            template_contents = session.exec(
                select(TemplateContent).where(TemplateContent.template_id == template_id)
            ).all()
            if not template_contents:
                continue


            content_list = [
                {
                    "notification_content_id": uuid7(),
                    "template_content_id": item.template_content_id,
                    "key": item.key,
                    "value": item.value  
                }
                for item in template_contents
            ]

            notifications_struct.append({
                "name": event.name,
                "notification_id": '',
                "domain_id": str(config.cat_domain_id),
                "distribution_list_id": str(config.distribution_list_id),
                "account_id": str(account_id),
                "template_id": str(template_id),
                "content": content_list
            })

        return notifications_struct

    except Exception as e:
        logger.error(f"get_notification_portal_payments_invoices: {e}")
        return Err(f"get_notification_portal_payments_invoices: {e}")
