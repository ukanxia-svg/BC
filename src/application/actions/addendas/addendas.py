import logging
from application.actions.custom_action import register_action
from domain.utils.constants import ErrorCode
from result import Ok, Err
from infrastructure.session_manager import SessionManager
from domain.entities.filter import FilterBilling
from domain.utils.status_proxy import StatusProxy

from domain.repositories.addendas.addendas import (
    AddendasRepository,
    ControlsForAddendaRepository,
    RegisterAddendasRepository,
)
from domain.entities.addendas.addendas import (
    Addenda,
    ControlsForAddenda,
    RegistersAddendasDetails,
    RegistersAddendasHeaders,
)
from domain.utils.replace_to_str import replace_to_str

logger = logging.getLogger(__name__)

@register_action("billing-collect.addendas.get.in")
def get_addendas(data, context):
    try:
        with SessionManager() as session_manager:
            addenda_repository = AddendasRepository(session_manager)
            filter = FilterBilling(**data)

            results = addenda_repository.addendas_get(filter)

            formatted_results = [
                replace_to_str(
                    {column: getattr(result, column) for column in result._fields}
                )
                for result in results
            ]

            return Ok(formatted_results)
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)

@register_action("billing-collect.control-types.get.in")
def get_control_types(data, context):
    try:
        with SessionManager() as session_manager:
            controls_repository = ControlsForAddendaRepository(session_manager)
            results = controls_repository.get_addendas_controls()

            formatted_results = [replace_to_str(result.model_dump()) for result in results]

            return Ok(formatted_results)

    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)
            
@register_action("billing-collect.addendas.add.in")
def create_new_addenda(data, context):
    try:
        with SessionManager() as session_manager:
            addenda_repository = AddendasRepository(session_manager)
            controls_repository = ControlsForAddendaRepository(session_manager)            

            proxy = StatusProxy()                
            data["object_status_id"] = proxy.buscar_por_nombre(
                "GENERICO", data["object_status_id"]
            )
            addenda_repository.addenda_add(Addenda(**data))

            if data.get("addenda_controls").get("header"):
                for control in data.get("addenda_controls").get("header"):
                    control["object_status_id"] = proxy.buscar_por_nombre(
                        "GENERICO", control.get("object_status_id")
                    )
                    controlRef = ControlsForAddenda(**control)
                    controlRef.control_position = "header"
                    controls_repository.controls_for_addenda_add(controlRef)
            if data.get("addenda_controls").get("detail"):
                for control in data.get("addenda_controls").get("detail"):
                    control["object_status_id"] = proxy.buscar_por_nombre(
                        "GENERICO", control.get("object_status_id")
                    )
                    controlRef = ControlsForAddenda(**control)
                    controlRef.control_position = "detail"
                    controls_repository.controls_for_addenda_add(controlRef)
            return Ok("Addenda created successfully")
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)
    
@register_action("billing-collect.addenda.update.in")
def update_addenda(data, context):
    try:
        with SessionManager() as session_manager:
            addenda_repository = AddendasRepository(session_manager)
            controls_repository = ControlsForAddendaRepository(session_manager)            

            proxy = StatusProxy()
            data["object_status_id"] = proxy.buscar_por_nombre(
                "GENERICO", data["object_status_id"]
            )
            addenda_repository.update_addenda(Addenda(**data))

            controls_repository.delete_addenda_controls_by_addenda(data.get("addenda_id"))

            if data.get("addenda_controls").get("header"):
                for control in data.get("addenda_controls").get("header"):
                    control["object_status_id"] = proxy.buscar_por_nombre(
                        "GENERICO", control.get("object_status_id")
                    )
                    controlRef = ControlsForAddenda(**control)
                    controlRef.control_position = "header"
                    controls_repository.controls_for_addenda_add(ControlsForAddenda(**control))
            if data.get("addenda_controls").get("detail"):
                for control in data.get("addenda_controls").get("detail"):
                    control["object_status_id"] = proxy.buscar_por_nombre(
                        "GENERICO", control.get("object_status_id")
                    )
                    controlRef = ControlsForAddenda(**control)
                    controlRef.control_position = "detail"
                    controls_repository.controls_for_addenda_add(ControlsForAddenda(**control))
            
            return Ok("Addenda updated successfully")
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)
    
@register_action("billing-collect.addenda-controls-by-client.get.in")
def get_addenda_controls_by_client(data, context):
    try:
        with SessionManager() as session_manager:
            controls_repository = ControlsForAddendaRepository(session_manager)

            formatted_results = []
            if(data.get("customer_id") or data.get("addenda_id")):
                results = controls_repository.controls_for_addenda_get(
                    data.get("customer_id"),
                    data.get("addenda_id")
                )

                formatted_results = [
                    replace_to_str(
                        {column: getattr(result, column) for column in result._fields}
                    )
                    for result in results
                ]
            
        return Ok(formatted_results)
            
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)
    
@register_action("billing-collect.addenda.delete.in")
def addenda_delete(data, context):
    try:
        with SessionManager() as session_manager:
            addendas_repository = AddendasRepository(session_manager)
            
            addendas_repository.delete_addenda(data["addenda_id"])

        return Ok("Deleted addenda successfully")
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)
    
@register_action("billing-collect.is-addenda-used.in")
def check_addenda_usage(data, context):
    try:
        with SessionManager() as session_manager:
            addendas_repository = AddendasRepository(session_manager)

            print("Result: ", addendas_repository.is_addenda_used(data["addenda_id"]))
            return Ok(addendas_repository.is_addenda_used(data["addenda_id"]))
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)