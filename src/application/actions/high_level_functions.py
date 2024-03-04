from datetime import datetime

import uuid
from result import Ok, Err
from infrastructure.session_transaction import session_transaction

from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_status import CatStatus

import pendulum
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


@session_transaction
def create_entity(entity_data, context):
    try:
        session = context["session"]
        entity = entity_data["model_class"](**entity_data["data"])
        email = context.get("email")
        entity.created_by = email
        entity.updated_by = email

        if "object_status_id" in entity_data["data"]:
            entity_data2 = {"status_name": entity_data["data"]["object_status_id"]}

            result = get_object_status_by_cat_status(entity_data2, context)

            if isinstance(result, Ok):
                object_statuses = result.value
                if object_statuses:
                    first_object_status_id_str = object_statuses[0]
                    entity_data["data"]["object_status_id"] = first_object_status_id_str
                    entity = entity_data["model_class"](**entity_data["data"])
                else:
                    logger.error("No se encontraron object statuses.")
            else:
                error_message = result.value
                logger.error("Error:", error_message)

        repository = entity_data["repository_class"](
            entity_data["model_class"], session
        )
        repository.add(entity)
        return Ok(f"{entity_data['model_class']} created successfully")
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@session_transaction
def update_entity(entity_data, context):
    primary_key_name = getattr(entity_data["model_class"], "__primary_key_name__", "id")

    if primary_key_name not in entity_data["data"]:
        return Err(
            f"Clave primaria '{primary_key_name}' no proporcionada en los datos."
        )

    if "data" not in entity_data or not isinstance(entity_data["data"], dict):
        return Err("Datos de actualización no proporcionados o en formato incorrecto.")

    session = context["session"]
    repository = entity_data["repository_class"](entity_data["model_class"], session)

    entity = entity_data["model_class"](**entity_data["data"])

    if "object_status_id" in entity_data["data"]:
        entity_data2 = {"status_name": entity_data["data"]["object_status_id"]}

        result = get_object_status_by_cat_status(entity_data2, context)

        if isinstance(result, Ok):
            object_statuses = result.value
            if object_statuses:
                entity.object_status_id = object_statuses[0]
            else:
                logger.error("No se encontraron object statuses.")
        else:
            error_message = result.value
            logger.error("Error:", error_message)

    try:
        email = context.get("email")
        entity.updated_by = email
        timezone = "America/Mexico_City"
        entity.updated_at = pendulum.now(timezone)

        repository.update(entity)
        return Ok(f"{entity_data['model_class']} actualizada exitosamente.")
    except Exception as e:
        return Err(f"Error al actualizar la entidad: {str(e)}")


@session_transaction
def delete_entity(entity_data, context):
    primary_key_name = getattr(entity_data["model_class"], "__primary_key_name__", "id")

    if primary_key_name not in entity_data["data"]:
        return Err(
            f"Clave primaria '{primary_key_name}' no proporcionada en los datos."
        )

    entity_id = entity_data["data"][primary_key_name]

    session = context["session"]

    repository = entity_data["repository_class"](entity_data["model_class"], session)

    entity = repository.get_by_id(entity_id, primary_key_name)

    if not entity:
        return Err(f"Entidad con {primary_key_name} = {entity_id} no encontrada.")

    try:
        repository.delete(entity)
        return Ok(
            f"{entity_data['model_class']} con {primary_key_name} = {entity_id} eliminada exitosamente."
        )
    except Exception as e:
        return Err(f"Error al eliminar la entidad: {str(e)}")


@session_transaction
def list_entities(entity_data, context):
    session = context["session"]
    repository = entity_data["repository_class"](entity_data["model_class"], session)
    entities = repository.list_all()

    entities_data = []
    for entity in entities:
        entity_dict = entity.model_dump()
        for key, value in entity_dict.items():
            if isinstance(value, uuid.UUID):
                entity_dict[key] = str(value)

                entity_data2 = {"object_status_id": entity_dict[key]}
                if key == "object_status_id":
                    result = get_cat_status_by_object_status_id(entity_data2, context)

                    if isinstance(result, Ok):
                        cat_status_info = result.value
                        logger.error(
                            f"El ObjectStatus con ID {cat_status_info['object_status_id']} está en estado {cat_status_info['cat_status_name']}."
                        )
                        entity_dict[key] = cat_status_info["cat_status_name"]
                    else:
                        error_message = result.value
                        logger.error(f"Error: {error_message}")

            elif isinstance(value, datetime):
                entity_dict[key] = str(value)
        entities_data.append(entity_dict)

    return Ok(entities_data)


@session_transaction
def get_entity_by_id(entity_data, context):
    session = context["session"]
    repository = entity_data["repository_class"](entity_data["model_class"], session)

    primary_key_name = getattr(entity_data["model_class"], "__primary_key_name__", "id")
    if primary_key_name not in entity_data["data"]:
        return Err(
            f"Clave primaria '{primary_key_name}' no proporcionada en los datos."
        )

    entity_id = entity_data["data"][primary_key_name]
    response = repository.get_by_id(entity_id, primary_key_name)

    if not response:
        return Err(entity_data["error_code"])

    serialized_response = response.dict()
    return Ok(serialized_response)


@session_transaction
def get_entity_by(entity_data, context):
    session = context["session"]
    repository = entity_data["repository_class"](entity_data["model_class"], session)

    search_criteria = entity_data.get("data", {})

    if not search_criteria:
        return Err("No se proporcionaron criterios de búsqueda.")

    response = repository.find_by(**search_criteria)

    if not response:
        return Err(entity_data.get("error_code", "Entidad no encontrada"))

    entities_data = []
    for entity in response:
        entity_dict = entity.model_dump()
        for key, value in entity_dict.items():
            if isinstance(value, uuid.UUID):
                entity_dict[key] = str(value)
            elif isinstance(value, datetime):
                entity_dict[key] = str(value)
        entities_data.append(entity_dict)

    return Ok(entities_data)


@session_transaction
def get_object_status_by_cat_status(entity_data, context):
    cat_status_name = entity_data.get("status_name")  # 'ACTIVO' o 'INACTIVO'

    cat_status_repository = context["repository_class"](CatStatus, context["session"])
    cat_statuses = cat_status_repository.find_by_name(cat_status_name)

    if not cat_statuses:
        return Err(f"No se encontró CatStatus con el nombre {cat_status_name}")

    cat_status = cat_statuses[0]
    object_status_repository = context["repository_class"](
        ObjectStatus, context["session"]
    )
    object_statuses = object_status_repository.find_by(
        cat_status_id=cat_status.cat_status_id
    )

    if not object_statuses:
        return Err(
            f"No se encontraron ObjectStatus relacionados con el CatStatus {cat_status_name}"
        )

    object_status_ids_str = [str(status.object_status_id) for status in object_statuses]

    return Ok(object_status_ids_str)


@session_transaction
def get_cat_status_by_object_status_id(entity_data, context):
    object_status_id_str = entity_data.get("object_status_id")
    try:
        object_status_id = uuid.UUID(object_status_id_str)
    except ValueError:
        return Err(f"El ID proporcionado {object_status_id_str} no es un UUID válido.")

    object_status_repository = context["repository_class"](
        ObjectStatus, context["session"]
    )
    object_status = object_status_repository.find_by(object_status_id=object_status_id)

    if not object_status:
        return Err(f"No se encontró ObjectStatus con el ID {object_status_id_str}")

    cat_status_repository = context["repository_class"](CatStatus, context["session"])

    cat_status = cat_status_repository.find_by(
        cat_status_id=object_status[0].cat_status_id
    )

    if not cat_status:
        return Err(
            f"No se encontró CatStatus asociado con el ObjectStatus ID {object_status_id_str}"
        )

    return Ok(
        {
            "object_status_id": str(object_status_id),
            "cat_status_name": cat_status[0].name,
        }
    )


@session_transaction
def search_entities(entity_data, context):
    session = context["session"]
    repository = entity_data["repository_class"](entity_data["model_class"], session)

    search_query = entity_data.get("search_query")
    search_columns = entity_data.get("search_columns")

    if not search_query or not search_columns:
        return Err(
            "Los criterios de búsqueda 'search_query' y 'search_columns' son necesarios."
        )

    try:
        results = repository.advanced_search(search_query, search_columns)
        if results:
            entities_data = []
            for entity in results:
                entity_dict = entity.model_dump()
                entities_data.append(entity_dict)
            return Ok(entities_data)
        else:
            return Err("No se encontraron resultados para la búsqueda proporcionada.")
    except Exception as e:
        return Err(f"Error al realizar la búsqueda avanzada: {str(e)}")
