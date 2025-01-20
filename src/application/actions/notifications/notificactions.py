import logging
import pendulum
from result import Ok, Err
from application.actions.custom_action import register_action
from domain.entities.notification.notification_configurations import NotificationConfig
from domain.entities.notification.notification_templates import NotificationTemplate
from domain.entities.notification.template_contents import TemplateContent
from domain.repositories.base_repository import BaseRepository
from domain.utils.constants import DOMAIN_BILLING_UUID, TZ
from domain.utils.response_message import ErrorMessage, OkMessage
from domain.utils.status_enums import Notificationtemplate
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
        logger.info("----------------------------------------------------") 
        logger.info(data)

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

            notification_config = NotificationConfig(**notification_config_data)
            exist_notification_config = BaseRepository(NotificationConfig, session).get_by_id(notification_config.config_id, 'config_id')
            if exist_notification_config:
                exist_notification_config.domain_id = notification_config.domain_id
                exist_notification_config.workflow_name = notification_config.workflow_name
                exist_notification_config.object_status_id = notification_config.object_status_id
                exist_notification_config.description = notification_config.description
                exist_notification_config.distribution_list_id = notification_config.distribution_list_id
                exist_notification_config.updated_by = context["email"]
                exist_notification_config.updated_at = pendulum.DateTime.now(TZ)
                BaseRepository(NotificationConfig, session).update(exist_notification_config)
            else:
                notification_config.template_id = services_config[0].get("template_id")
                notification_config.created_by = notification_config.updated_by = context["email"]
                BaseRepository(NotificationConfig, session).add(notification_config)

            notification_template_data = services_config[0]  
            notification_template = NotificationTemplate(**notification_template_data)
            exist_notification_template= BaseRepository(NotificationTemplate, session).get_by_id(notification_template.template_id, 'template_id')
            if exist_notification_template:
                exist_notification_template.template_id = notification_template.template_id
                exist_notification_template.service_account_id = notification_template.service_account_id
                exist_notification_template.updated_by = context["email"]
                exist_notification_template.updated_at = pendulum.DateTime.now(TZ)
                BaseRepository(NotificationTemplate, session).update(exist_notification_template)
            else: 
                notification_template.name = notification_config.workflow_name
                notification_template.description = notification_config.description
                notification_template.object_status_id = Notificationtemplate.ACTIVO.value
                notification_template.created_by = notification_template.updated_by = context["email"]
                BaseRepository(NotificationTemplate, session).add(notification_template)

            contents = notification_template_data.get("contents", [])
            if contents:
                for item_template in contents:
                    template_content = TemplateContent(**item_template)
                    exist_template_content = BaseRepository(TemplateContent, session).get_by_id(template_content.template_content_id, 'template_content_id')  
                    if exist_template_content:
                        exist_template_content.value = template_content.value
                        exist_template_content.key = template_content.key
                        exist_template_content.updated_by = context["email"]
                        exist_template_content.updated_at = pendulum.DateTime.now(TZ)
                        BaseRepository(TemplateContent, session).update(exist_template_content)
                    else: 
                        template_content.template_id = notification_template.template_id
                        template_content.created_by = template_content.updated_by = context["email"]
                        BaseRepository(TemplateContent, session).add(template_content)

            return Ok(OkMessage.SUCCESSFUL_OPERATION.value)
    
    except Exception as e:
        logger.error(f"{context['event']}: {e}")
        return Err(f"{ErrorMessage.UNEXPECTED_ERROR.value}, {e}")
    