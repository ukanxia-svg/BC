import logging
from result import Ok, Err

from application.actions.custom_action import register_action
from infrastructure.repositories.Subsidiaries.subsidiary_parameters_repository import SubsidiaryParametersRepository
from domain.utils.constants import ErrorCode
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)


@register_action("billing-collect.subsidiary-parameters.get.in")
def get_subsidiary_parameters(data, context):
    """
    Obtiene los parámetros de configuración de una sucursal.
    
    Args:
        data: Diccionario con:
            - subsidiary_id (str): ID de la sucursal (requerido)
        context: Contexto de la petición
        
    Returns:
        Ok con los parámetros encontrados o Err si hay error
    """
    try:
        subsidiary_id = data.get("subsidiary_id")
        
        if not subsidiary_id:
            return Err("subsidiary_id es requerido")
        
        with SessionManager() as session_manager:
            repository = SubsidiaryParametersRepository(session_manager.session)
            parameters = repository.get_by_subsidiary_id(subsidiary_id)
            
            if not parameters:
                logger.info(f"No se encontraron parámetros para la sucursal {subsidiary_id}")
                return Ok(None)
            
            result = {
                "subsidiary_parameter_id": str(parameters.subsidiary_parameter_id),
                "subsidiary_id": str(parameters.subsidiary_id),
                "is_modify_iva": parameters.is_modify_iva
            }
            
            logger.info(f"Parámetros obtenidos para sucursal {subsidiary_id}")
            return Ok(result)
            
    except Exception as e:
        logger.error(f"Error al obtener parámetros de sucursal: {str(e)}")
        return Err(f"{ErrorCode.INTERNAL_ERROR.value}: {str(e)}")

