import logging

import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_cities import CatCities
from domain.repositories.catalogs.cat_cities import CatCitiesRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("system.cities.created")
def city_created(data, context):
    try:
        usuario = data.get("created_by", context.get("email", ""))
        creation_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            city_data = CatCities(**data)
            city_data.created_by = usuario
            city_data.created_at = creation_time
            cities_repo = CatCitiesRepository(session_manager)
            cities_repo.cat_city_add(city_data)
            logger.info(f"request_id: {context.get('request_id')} - sending response: SUCCESS: City created")
            return Ok("SUCCESS: City created")
    except Exception as e:
        logger.error(f"request_id: {context.get('request_id')} - sending response: ERR: CatCities: {str(e)}")
        return Err(f"ERR: CatCities: {str(e)}")

@register_action("system.cities.updated")
def city_updated(data, context):
    try:
        usuario = data.get("updated_by", context.get("email", ""))
        update_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            city_data = CatCities(**data)
            city_data.updated_by = usuario
            city_data.updated_at = update_time
            cities_repo = CatCitiesRepository(session_manager)
            cities_repo.cat_city_update(city_data)
            logger.info(f"request_id: {context.get('request_id')} - sending response: SUCCESS: City updated")
            return Ok("SUCCESS: City updated")
    except Exception as e:
        logger.error(f"request_id: {context.get('request_id')} - sending response: ERR: CatCities: {str(e)}")
        return Err(f"ERR: CatCities: {str(e)}")

