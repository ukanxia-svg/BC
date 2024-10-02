from uuid import UUID
import pendulum
from result import Err, Ok
from sqlalchemy import delete, select, update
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


@register_action("system.object.created")
def create_object(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information

            data_entity = ObjectStatusFilter(**data)
            class_cat_object = data_entity.cat_object.to_dict()
            model_cat_object = CatObjects(**class_cat_object)

            cat_object_repository = CatObjectRepository(CatObjects, session_manager)
            instance_cat_object = CatObjects()
            instance_cat_object.cat_object_id = model_cat_object.cat_object_id
            instance_cat_object.name = model_cat_object.name
            instance_cat_object.short_name = model_cat_object.short_name
            instance_cat_object.long_name = model_cat_object.long_name
            instance_cat_object.created_by = user
            instance_cat_object.created_at = pendulum.now(tz=TZ)

            cat_object_repository.cat_object_add(instance_cat_object)


            object_status_repository = ObjectStatusRepository(ObjectStatus, session_manager)
            x = 0
            for row_cat_status in data_entity.status:
                model_object_status = ObjectStatus()
                model_object_status.object_status_id = data_entity.object_status_ids[x]
                model_object_status.cat_object_id = data_entity.cat_object.cat_object_id
                model_object_status.cat_status_id = row_cat_status.cat_status_id
                model_object_status.created_by = user
                model_object_status.created_at = pendulum.now(tz=TZ)

                object_status_repository.object_status_add(model_object_status)
                x += 1

        return Ok("Cat_Object created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.object.updated")
def update_object(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information

            data_entity = ObjectStatusFilter(**data)
            cat_object_repository = CatObjectRepository(CatObjects, session_manager)
            object_status_repository = ObjectStatusRepository(ObjectStatus, session_manager)

            elements = object_status_repository.list(select(ObjectStatus)
                                   .where(ObjectStatus.cat_object_id == data_entity.cat_object.cat_object_id)
                                   .order_by(ObjectStatus.cat_object_id))

            elementsDB_ids = []
            i = 0
            for item in elements:                
                 [elementsDB_ids.append(str(obj.cat_status_id)) for obj in item]
                
            data_status_ids = [UUID(obj.cat_status_id) for obj in data_entity.status]
            cat_object = data_entity.cat_object
            missing_ids = [id for id in data_status_ids if id not in elementsDB_ids]
            match_missing_objects = [obj for obj in data_entity.status if UUID(obj.cat_status_id) in missing_ids]
        
            cat_object_repository.query(
                update(CatObjects)
                .where(CatObjects.cat_object_id == cat_object.cat_object_id)
                .values(
                    name = cat_object.name,
                    short_name = cat_object.short_name,
                    long_name = cat_object.long_name,
                    updated_by = user,
                    updated_at = pendulum.now(tz=TZ)
                    ))
            
            extra_ids = [id for id in elementsDB_ids if id not in data_status_ids]
            for status in extra_ids:
                object_status_repository.query(
                    delete(ObjectStatus).where(ObjectStatus.cat_object_id == cat_object.cat_object_id,
                                            ObjectStatus.cat_status_id == status)
                                            )
            i=0
            for status in match_missing_objects:
                objects_status = ObjectStatus()
                objects_status.object_status_id = data_entity.object_status_ids[i]
                objects_status.cat_status_id = status.cat_status_id
                objects_status.cat_object_id = cat_object.cat_object_id
                objects_status.updated_by = user
                objects_status.updated_at = pendulum.now(tz=TZ)
                object_status_repository.object_status_update(objects_status)
                i+=1

        return Ok("Cat_Object updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")