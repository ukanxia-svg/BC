import pendulum
import logging

from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_neighborhoods import CatNeighborhoods
from domain.repositories.catalogs.cat_neighborhoods import CatNighborhoodsRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("system.neighborhoods.created")
def cat_neighborhoods_created(data, context):
    try:
        usuario = data.get("created_by", context.get("email",""))
        creation_time = pendulum.now(tz=TZ)
        neighborhood_data = CatNeighborhoods(**data)
        neighborhood_data.created_at = creation_time
        neighborhood_data.created_by = usuario
        with SessionManager() as session_manager:
            neighborhood_repo = CatNighborhoodsRepository(session_manager)
            neighborhood_repo.cat_neighborhood_add(neighborhood_data)
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: Colonia creada")
            return Ok("SUCCESS: Colonia creada")
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: ERROR: {str(e)}")
        return Err(f"ERR: CatNeoghborhoods: {str(e)}")


@register_action("system.neighborhoods.updated")
def cat_neighborhoods_updated(data, context):
    try:
        usuario = data.get("updated_by", context.get("email",""))
        update_time = pendulum.now(tz=TZ)
        neighborhood_data = CatNeighborhoods(**data)
        neighborhood_data.updated_at = update_time
        neighborhood_data.updated_by = usuario
        with SessionManager() as session_manager:
            neighborhood_repo = CatNighborhoodsRepository(session_manager)
            neighborhood_repo.cat_neighborhood_update(neighborhood_data)
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: Colonia actualizada")
            return Ok("SUCCESS: Colonia actualizada")
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: ERROR: {str(e)}")
        return Err(f"ERR: CatNeighborhoods: {str(e)}")