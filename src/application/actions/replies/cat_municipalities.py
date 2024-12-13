import logging
import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_municipalities import CatMunicipalities
from domain.repositories.catalogs.cat_municipalities import CatMunicipalitiesRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("system.municipalities.created")
def municipality_created(data, context):
    try:
        usuario = data.get("created_by", context.get("email", ""))
        creation_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            municipality_data = CatMunicipalities(**data)
            municipality_data.created_by = usuario
            municipality_data.created_at = creation_time
            municipalities_repo = CatMunicipalitiesRepository(session_manager)
            municipalities_repo.cat_municipality_add(municipality_data)
            logger.info(f"request_id: {context.get('request_id')} - sending response: SUCCESS: Municipio creado")
            return Ok("SUCCESS: Municipio creado")
    except Exception as e:
        logger.error(f"request_id: {context.get('request_id')} - sending response: ERR: CatMunicipalities: {str(e)}")
        return Err(f"ERR: CatMunicipalities: {str(e)}")

@register_action("system.municipalities.updated")
def municipality_updated(data, context):
    try:
        usuario = data.get("updated_by", context.get("email", ""))
        update_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            municipality_data = CatMunicipalities(**data)
            municipality_data.updated_by = usuario
            municipality_data.updated_at = update_time
            municipalities_repo = CatMunicipalitiesRepository(session_manager)
            municipalities_repo.cat_municipality_update(municipality_data)
            return Ok("SUCCESS: Municipio actualizado")
    except Exception as e:
        logger.error(f"request_id: {context.get('request_id')} - sending response: ERR: CatMunicipalities: {str(e)}")
        return Err(f"ERR: CatMunicipalities: {str(e)}")
