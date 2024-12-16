import logging
import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_states import CatStates
from domain.repositories.catalogs.cat_states import CatStatesRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("system.states.created")
def state_created(data, context):
    try:
        usuario = data.get("created_by", context.get("email", "unknown"))
        creation_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            state_data = CatStates(**data)
            state_data.created_by = usuario
            state_data.created_at = creation_time
            states_repo = CatStatesRepository(session_manager)
            states_repo.cat_state_add(state_data)
            logger.info(f"request_id: {context.get('request_id')} - sending response: SUCCESS: State created")
            return Ok("SUCCESS: State created")
    except Exception as e:
        logger.error(f"request_id: {context.get('request_id')} - sending response: ERR: CatStates: {str(e)}")
        return Err(f"ERR: CatStates: {str(e)}")

@register_action("system.states.updated")
def state_updated(data, context):
    try:
        usuario = data.get("updated_by", context.get("email", ""))
        update_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            state_data = CatStates(**data)
            state_data.updated_by = usuario
            state_data.updated_at = update_time
            states_repo = CatStatesRepository(session_manager)
            states_repo.cat_state_update(state_data)
            logger.info(f"request_id: {context.get('request_id')} - sending response: SUCCESS: State updated")
            return Ok("SUCCESS: State updated")
    except Exception as e:
        logger.error(f"request_id: {context.get('request_id')} - sending response: ERR: CatStates: {str(e)}")
        return Err(f"ERR: CatStates: {str(e)}")
