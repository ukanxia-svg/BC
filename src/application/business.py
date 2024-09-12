import logging
from result import Err, Ok
from google.protobuf.json_format import MessageToDict
from domain.utils.constants import ErrorCode, Information
from application.events_manager import DOMAIN_EVENTS
from application.repply_events_manager import ACTIONS
from domain.utils.data_sanitization_utils import deep_type_to_string
from .actions import call


logger = logging.getLogger(__name__)


def business_logic(data, context) -> dict:

    event = context.event

    data_entity = {}
    if data:
        data_entity = MessageToDict(data, preserving_proto_field_name=True)

    try:
        features = Information(data=data_entity, context=context, domain_events=DOMAIN_EVENTS)
        if (action := ACTIONS.get(event, None)):
            action_response = action(features)
        else:
            action_response = call(features)
    except Exception as e:
        logger.error(e)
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

    return result
