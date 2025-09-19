import logging
from domain.utils.status_enums import TemplateContentType
from sqlmodel import select
from uuid_extensions import uuid7
import pendulum
from result import Ok, Err
from application.actions.custom_action import register_action
from application.events_manager import DOMAIN_EVENTS
from domain.entities.notification.notification_configurations import NotificationConfig
from domain.entities.notification.notification_config_account import NotificationConfigAccount
from domain.entities.notification.notification_event import NotificationEvent
from domain.entities.notification.template_contents import TemplateContent
from domain.entities.notification.accounts import Account, CatService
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

        if notification_config_data.get("cat_domain_id") != DOMAIN_BILLING_UUID:
            logger.error(f"notification_configuration_create: {ErrorMessage.DATA_NECESSARY.value} NO DOMAIN_BILLING_UUID")
            return Err(ErrorMessage.DATA_NECESSARY.value)

        with SessionManager() as session_manager:
            session = session_manager.session

            repo_config = BaseRepository(NotificationConfig, session)
            repo_config_account = BaseRepository(NotificationConfigAccount, session)

            notification_config = NotificationConfig(**notification_config_data)

            exist_notification_config = repo_config.get_by_id(notification_config.config_id, 'config_id')
            if exist_notification_config:
                exist_notification_config.cat_domain_id = notification_config.cat_domain_id
                exist_notification_config.workflow_name = notification_config.workflow_name
                exist_notification_config.object_status_id = notification_config.object_status_id
                exist_notification_config.description = notification_config.description
                exist_notification_config.distribution_list_id = notification_config.distribution_list_id
                exist_notification_config.updated_by = email
                exist_notification_config.updated_at = pendulum.DateTime.now(TZ)
                repo_config.update(exist_notification_config)
            else:
                notification_config.created_by = notification_config.updated_by = email
                repo_config.add(notification_config)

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

        notification_event_results = BaseRepository(NotificationEvent, session).find_by(event=event)
        if not notification_event_results:
            return struct_notification

        for item_notification_event in notification_event_results:
           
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
                })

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


# Proceso para inapps en el futuro

def _is_valid_service(service):
    return service and service.name in ("email", "in-app")


def _create_email_content_list(template_contents):
    content_list = []
    for item in template_contents:
        content_list.append({
            'notification_content_id': uuid7(),
            'template_content_id': item.template_content_id,
            'key': item.key,
            'value': item.value
        })
    return content_list


def _create_inapp_content_list(template_contents):
    content_list = []
    for item in template_contents:
        content_list.append({
            'notification_content_id': uuid7(),
            'template_content_id': item.template_content_id,
            'value': item.value
        })
    return content_list


def _process_email_notification(notification_config, account_id, template_id, template_contents):
    content_list = _create_email_content_list(template_contents)
    return {
        "data": {
            "notification_data": {
                "notification_id": str(uuid7()),
                "domain_id": str(notification_config.cat_domain_id),
                "account_id": str(account_id),
                "distribution_list_id": str(notification_config.distribution_list_id),
                "template_id": str(template_id),
                "sent_message": "",
                "content": content_list
            }
        }
    }


def _process_inapp_notification(notification_config, account_id, template_contents, event):
    content_list = _create_inapp_content_list(template_contents)
    in_app_payload = {
        "notification_id": str(uuid7()),
        "domain_id": str(notification_config.cat_domain_id),
        "distribution_list_id": str(notification_config.distribution_list_id),
        "account_id": str(account_id),
        "configuration_id": str(notification_config.config_id),
        "content": content_list
    }
    send_notification({"notification_data": in_app_payload}, event)


def _process_account_relation(session, account_relation, notification_config, event, struct_notification):
    account_id = account_relation.account_id
    template_id = account_relation.template_id

    account = BaseRepository(Account, session).get_by_id(account_id, "account_id")
    if not account:
        return
    
    service = BaseRepository(CatService, session).get_by_id(account.service_id, "service_id")
    if not _is_valid_service(service):
        return

    template_contents = BaseRepository(TemplateContent, session).find_by(
        template_id=template_id,
        object_type_id=TemplateContentType.DINAMICO.value
    )
    if not template_contents:
        return

    if service.name == "email":
        email_notification = _process_email_notification(
            notification_config, account_id, template_id, template_contents
        )
        struct_notification.append(email_notification)
    elif service.name == "in-app":
        _process_inapp_notification(
            notification_config, account_id, template_contents, event
        )


def _process_notification_event(session, item_notification_event, event, struct_notification):
    notification_config = BaseRepository(NotificationConfig, session).get_by_id(
        item_notification_event.config_id, "config_id"
    )
    if not notification_config:
        return

    config_accounts = BaseRepository(NotificationConfigAccount, session).find_by(
        config_id=item_notification_event.config_id
    )
    if not config_accounts:
        return

    for account_relation in config_accounts:
        _process_account_relation(
            session, account_relation, notification_config, event, struct_notification
        )


def new_get_struct_config_notification(event, session):
    try:
        struct_notification = []

        if isinstance(session, SessionManager):
            session = session.session

        notification_event_results = BaseRepository(NotificationEvent, session).find_by(event=event)
        if not notification_event_results:
            return struct_notification

        for item_notification_event in notification_event_results:
            _process_notification_event(session, item_notification_event, event, struct_notification)

        return struct_notification

    except Exception as e:
        logger.error(f"get_struct_config_notification: {e}")
        return Err(f"get_struct_config_notification: {e}")