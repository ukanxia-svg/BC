import logging
import pendulum
from result import Err, Ok
from sqlalchemy import delete, select
from application.actions.custom_action import register_action
from domain.entities.catalogs.object_status import ObjectStatus
from infrastructure.session_manager import SessionManager
from domain.entities.catalogs.cat_object import CatObjects
from domain.repositories.catalogs.cat_object import CatObjectRepository
from domain.repositories.catalogs.object_status import ObjectStatusRepository
from domain.entities.filter import ObjectStatusFilter
from domain.utils.constants import TZ

logger = logging.getLogger(__name__)

@register_action("system.object.created")
def create_object(information, context):
    try:
        user = context["email"]
        creation_time = pendulum.now(tz=TZ)
        data = information

        data_entity = ObjectStatusFilter(**data)
        data_object = data_entity.cat_object
        data_object.created_by = user
        data_object.created_at = creation_time

        data_relation = [
            ObjectStatus(
                cat_object_id=data_object.cat_object_id,
                cat_status_id=status.cat_status_id,
                object_status_id=status.object_status_id,
                created_by=user,
                created_at=creation_time
            )
            for status in data_entity.object_status
        ]

        with SessionManager() as session_manager:
            cat_object_repository = CatObjectRepository(CatObjects, session_manager)
            cat_object_repository.cat_object_add(data_object)
            object_status_repository = ObjectStatusRepository(ObjectStatus, session_manager)
            for object_status in data_relation:
                object_status_repository.object_status_add(object_status)
    
            response = 'Cat_Object created successfully'
            logger.info(f"request_id : {context.get('request_id')} - sending message: SUCCESS: {response}")
            return Ok(response)
    except Exception as e:
        return Err(f"Error: ObjectStatus Create: no se ha completado la replica de datos {str(e)}")

@register_action("system.object.updated")
def update_object(information, context):
    try:
        user = context["email"]
        update_time = pendulum.now(tz=TZ)
        data = information

        data_entity = ObjectStatusFilter(**data)
        data_object = data_entity.cat_object
        data_object.updated_by = user
        data_object.updated_at = update_time

        incoming_data_relation = [
            ObjectStatus(
                cat_object_id=data_object.cat_object_id,
                cat_status_id=status.cat_status_id,
                object_status_id=status.object_status_id,
                created_by=user,
                created_at=update_time
            )
            for status in data_entity.object_status
        ]

        with SessionManager() as session_manager:
            cat_object_repository = CatObjectRepository(CatObjects, session_manager)
            cat_object_repository.cat_object_update(data_object)
            object_status_repository = ObjectStatusRepository(ObjectStatus, session_manager)
            existing_data_relation = object_status_repository.list(
                select(ObjectStatus).where(ObjectStatus.cat_object_id == data_object.cat_object_id)
            )

            incoming_ids = {status.object_status_id for status in incoming_data_relation}
            existing_ids = {str(status.object_status_id) for status in existing_data_relation}

            new_statuses = incoming_ids - existing_ids
            removed_statuses = existing_ids - incoming_ids
            
            for object_status in incoming_data_relation:
                if object_status.object_status_id in new_statuses:
                    object_status_repository.object_status_add(object_status)

            for object_status in existing_data_relation:
                if str(object_status.object_status_id) in removed_statuses:
                    try:
                        object_status_repository.query(
                            delete(ObjectStatus).where(ObjectStatus.object_status_id == object_status.object_status_id)
                        )
                    except Exception as e:
                        logger.error(f"request_id : {context.get('request_id')} - Error: ObjectStatus Update: no se puede eliminar el object_status_id {object_status.object_status_id}")
    
            response = 'Cat_Object updated successfully'
            logger.info(f"request_id : {context.get('request_id')} - sending message: SUCCESS: {response}")
            return Ok(response)
    except Exception as e:
        return Err(f"Error: ObjectStatus Update: no se ha completado la replica de datos {str(e)}")