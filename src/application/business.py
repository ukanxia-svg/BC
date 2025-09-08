import logging
from result import Err, Ok
from google.protobuf.json_format import MessageToDict
from domain.utils.constants import ErrorCode, Information
from application.events_manager import DOMAIN_EVENTS
from domain.utils.data_sanitization_utils import deep_type_to_string
from .actions import call


logger = logging.getLogger(__name__)


def business_logic(data, context, tools) -> dict:
    logger.debug(f"business_logic: {data}")
    logger.debug(f"context: {context}")
    event = context.event

    data_entity = {}
    if data:
        data_entity = MessageToDict(data, preserving_proto_field_name=True)

    try:
        features = Information(data=data_entity, context=context, domain_events=DOMAIN_EVENTS, tools=tools)
        action_response = call(features)
        if isinstance(action_response, Err):
            logger.error(f"Action failed: {action_response}")
            return None
        logger.debug(f"invoke action: {action_response}")
    except Exception as e:
        logger.error(f"Error executing action {event}: {e}", exc_info=True)
        action_response = Err(ErrorCode.UNEXPECTED_ERROR.value)

    match action_response:
        case Ok(value):
            logger.info(f"action_response: {action_response}")
            result = {
                "response": deep_type_to_string(value),
                "domain_events": DOMAIN_EVENTS.get(event),
                "error": None,
            }
        case Err(error):
            logger.error(f"action_response: {action_response}")
            result = {"error": error}
        case _:
            logger.error(f"action_response inesperado: {action_response!r}")
            result = {"error": f"Invalid response type: {type(action_response)}"}

    return result
