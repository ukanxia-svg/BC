import logging
import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_zips import CatZips
from domain.repositories.catalogs.cat_zips import CatZipsRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)
@register_action("system.zips.created")
def zip_created(data, context):
    try:
        usuario = data.get("created_by", context.get("email", ""))
        creation_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            zip_data = CatZips(**data)
            zip_data.created_by = usuario
            zip_data.created_at = creation_time
            zips_repo = CatZipsRepository(session_manager)
            zips_repo.cat_zip_add(zip_data)
            logger.info(f"request_id: {context.get('request_id')} - sending response: SUCCESS: Zip created")
            return Ok("SUCCESS: Cosdigo postal creado")
    except Exception as e:
        logger.error(f"request_id: {context.get('request_id')} - sending response: ERR: CatZips: {str(e)}")
        return Err(f"ERR: CatZips: {str(e)}")

@register_action("system.zips.updated")
def zip_updated(data, context):
    try:
        usuario = data.get("updated_by", context.get("email", ""))
        update_time = pendulum.now(tz=TZ)
        with SessionManager() as session_manager:
            zip_data = CatZips(**data)
            zip_data.updated_by = usuario
            zip_data.updated_at = update_time
            zips_repo = CatZipsRepository(session_manager)
            zips_repo.cat_zip_update(zip_data)
            logger.info(f"request_id: {context.get('request_id')} - sending response: SUCCESS: Codigo postal actualizado")
            return Ok("SUCCESS: Codigo postal actualizado")
    except Exception as e:
        logger.error(f"request_id: {context.get('request_id')} - sending response: ERR: CatZips: {str(e)}")
        return Err(f"ERR: CatZips: {str(e)}")
