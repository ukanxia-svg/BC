
import logging
import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_regions import CatRegions
from domain.repositories.catalogs.cat_regions import CatRegionsRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("system.regions.created")
def region_created(data, context):
    try:
        usuario = data.get("created_by", context.get("email", ""))
        creation_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            region_data = CatRegions(**data)
            region_data.created_by = usuario
            region_data.created_at = creation_time
            regions_repo = CatRegionsRepository(session_manager)
            regions_repo.cat_regions_add(region_data)
            logger.info(f"request_id: {context['request_id']}: sending response: SUCCESS: Region creada exitosamente")
            return Ok("SUCCESS: Region creada exitosamente")
    except Exception as e:
        logger.error(f"request_id: {context['request_id']}: sending response: ERR: CatRegion: {str(e)}")
        return Err(f"ERR: CatRegion: {str(e)}")


@register_action("system.regions.updated")
def region_updated(data, context):
    try:
        usuario = data.get("updated_by", context.get("email", ""))
        update_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            region_data = CatRegions(**data)
            region_data.updated_by = usuario
            region_data.updated_at = update_time
            regions_repo = CatRegionsRepository(session_manager)
            regions_repo.cat_regions_update(region_data)
            logger.info(f"request_id: {context['request_id']}: sending response: SUCCESS: Region actualizada")
            return Ok("SUCCESS: Region actualizada")
    except Exception as e:
        logger.error(f"request_id: {context['request_id']}: sending response: ERR: CatRegion: {str(e)}")
        return Err(f"ERR: CatRegion: {str(e)}")