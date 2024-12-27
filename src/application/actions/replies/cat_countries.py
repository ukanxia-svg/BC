import logging
import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_countries import CatCountries
from domain.repositories.catalogs.cat_countries import CatCountriesRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager


logger = logging.getLogger(__name__)

@register_action("system.countries.created")
def country_created(data, context):
    try:
        usuario = data.get("created_by", context.get("email", ""))
        creation_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            country_data = CatCountries(**data)
            country_data.created_by = usuario
            country_data.created_at = creation_time
            countries_repo = CatCountriesRepository(session_manager)
            countries_repo.cat_countries_add(country_data)
            logger.info(f"request_id: {context['request_id']}: sending response: SUCCESS: Pais creado")
            return Ok("SUCCESS: Pais creado")
    except Exception as e:
        logger.error(f"request_id: {context['request_id']}: sending response: ERR: CatCountries: {str(e)}")
        return Err(f"ERR: CatCountries: {str(e)}")

@register_action("system.countries.updated")
def country_updated(data, context):
    try:
        usuario = data.get("updated_by", context.get("email", ""))
        update_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            country_data = CatCountries(**data)
            country_data.updated_by = usuario
            country_data.updated_at = update_time
            countries_repo = CatCountriesRepository(session_manager)
            countries_repo.cat_countries_update(country_data)
            logger.info(f"request_id: {context['request_id']}: sending response: SUCCESS: Pais actualizado")
            return Ok("SUCCESS: Pais actualizado")
    except Exception as e:
        logger.error(f"request_id: {context['request_id']}: sending response: ERR: CatCountries: {str(e)}")
        return Err(f"ERR: CatCountries: {str(e)}")
