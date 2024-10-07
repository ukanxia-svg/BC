from uuid import UUID
import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.catalogs.object_status import ObjectStatus
from infrastructure.session_manager import SessionManager
from domain.entities.catalogs.cat_object import CatObjects
from domain.entities.catalogs.cat_status import CatStatus
from domain.repositories.catalogs.cat_object import CatObjectRepository
from domain.repositories.catalogs.cat_status import CatStatusRepository
from domain.repositories.catalogs.object_status import ObjectStatusRepository
from domain.entities.filter import ObjectStatusFilter
from domain.utils.constants import TZ


@register_action("system.status.created")
def create_status(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information

            cat_status = CatStatus(**data)
            cat_status.created_by = user
            cat_status.created_at = pendulum.now(tz=TZ)

            cat_object_repository = CatStatusRepository(CatStatus, session_manager)
            cat_object_repository.cat_status_add(cat_status)

            return Ok("Cat_Status created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.status.updated")
def update_status(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information

            cat_status = CatStatus(**data)

            cat_status.updated_by = user
            cat_status.updated_at = pendulum.now(tz=TZ)

            cat_object_repository = CatStatusRepository(CatStatus, session_manager)
            cat_object_repository.cat_status_update(cat_status)
            return Ok("Cat_Status updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")