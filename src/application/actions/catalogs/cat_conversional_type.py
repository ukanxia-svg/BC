

import logging
from application.actions.custom_action import register_action
from domain.repositories.catalogs.cat_conversion_type_repository import Conversion_Type_Repository
from infrastructure.session_transaction import session_transaction


from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.filter import FilterContract, FilterConversionType
from domain.repositories.Contract.contract import ContractRepository
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("billing-collect.conversion-type-by-id.search.in")
def search_conversion_type_by_Id_action(_filterContract, context):

    filters = FilterConversionType(**_filterContract)

    with SessionManager() as session_manager:
        contract_repo = Conversion_Type_Repository(session_manager)
        search_results = contract_repo.search_conversion_type(filters)

        return Ok(deep_type_to_string(search_results))
    
@register_action("billing-collect.value-conversion-type-by-id.search.in")
def search_value_conversion_type_by_Id_action(_filterContract, context):
    try:
        logger.debug("Mensaje de Debug: Iniciando búsqueda de valor de tipo de conversión.")

        filters = FilterConversionType(**_filterContract)
        logger.debug(f"Mensaje de Debug: Filtros recibidos: {filters}")

        with SessionManager() as session_manager:
            contract_repo = Conversion_Type_Repository(session_manager)

            result = contract_repo.get_conversion_value_by_currency(filters.cat_conversion_type_id)

            logger.info("Mensaje Informativo: Conversión realizada correctamente.")
            return Ok(result)

    except ValueError as ve:
        logger.warning(f"Mensaje de Advertencia: Error de validación en filtros - {ve}")
        return Err(str(ve))

    except Exception as e:
        logger.error(f"Mensaje de Error: Error en búsqueda de tipo de conversión - {e}")
        logger.critical("Mensaje Crítico: La búsqueda del tipo de conversión falló de forma inesperada.")
        return Err(str(e))