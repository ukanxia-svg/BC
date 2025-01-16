import logging
from result import Ok, Err
from application.actions.custom_action import register_action
logger = logging.getLogger(__name__)


@register_action("notifications.configuration.created")
def associate_customer_in(data, context):
    logger.info("----------------------------------------------------") 
    logger.info(data) 
    logger.info("----------------------------------------------------") 
    logger.info(context) 
    logger.info("----------------------------------------------------") 

    return Ok("Ok")
