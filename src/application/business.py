import logging
from result import Err, Ok
from google.protobuf.json_format import MessageToDict
from domain.utils.constants import ErrorCode, Information
from application.events_manager import DOMAIN_EVENTS
from .actions import call


logger = logging.getLogger(__name__)


def business_logic(data, context) -> dict:

    event = context.event

    data_entity = None
    if data:
        data_entity = MessageToDict(data, preserving_proto_field_name=True)

    try:
        features = Information(data=data_entity, context=context)
        action_response = call(features)
    except Exception as e:
        logger.error(e)
        action_response = Err(ErrorCode.UNEXPECTED_ERROR.value)

    result = None

    match action_response:
        case Ok(value):
            logger.info(f"action_response: {action_response}")
            result = {
                "response": value,
                "domain_events": DOMAIN_EVENTS[event],
                "error": None,
            }
        case Err(error):
            logger.error(f"action_response: {action_response}")
            result = {"error": error}

    return result
