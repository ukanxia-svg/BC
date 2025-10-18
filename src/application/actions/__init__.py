import os
import importlib.util
import sys
from pathlib import Path
from domain.entity_config import MODEL_MAP, REPOSITORY_MAP
from domain.repositories.SearchableRepository import SearchableRepository
from domain.utils.paginate import paginateCatalogs
from domain.utils.serialization import make_serializable
from .custom_action import ACTION_MAP, EVENT_TOOLS
from result import Err, Ok

from domain.utils.constants import ErrorCode
import logging

logger = logging.getLogger(__name__)


def load_actions_from_directory(
    directory="actions", exclude_files=["__init__.py", "high_level_functions.py"]
):

    src_directory = Path(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
    action_directory = src_directory / directory

    for filepath in action_directory.rglob("*.py"):
        filename = filepath.name
        
        if filename in exclude_files:
            continue
        
        module_name = filename[:-3]
        
        try:
            spec = importlib.util.spec_from_file_location(module_name, str(filepath))
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
        except ModuleNotFoundError as e:
            logger.warning(f"Skipping actions module '{filename}' due to missing dependency: {e}")
        except ImportError as e:
            logger.warning(f"Skipping actions module '{filename}' due to import error: {e}")
        except SyntaxError as e:
            logger.error(f"Syntax error in actions module '{filename}': {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error loading actions module '{filename}': {e}", exc_info=True)
            raise


operation_name_cache = {}


def adapt_operation_name(operation_name):
    if operation_name in operation_name_cache:
        return operation_name_cache[operation_name]

    for action_suffix in ACTION_MAP.keys():
        if operation_name.endswith(action_suffix):
            operation_name_cache[operation_name] = action_suffix
            return action_suffix
    error_result = Err(ErrorCode.UNSUPPORTED_EVENT.value)
    operation_name_cache[operation_name] = error_result
    return error_result

def call(information):
    event = information.context.event
    data = information.data
    logger.debug(f"call event: {event}, data: {data}")
    
    # Encontrar función del evento
    func = _find_event_function(event)
    if not func:
        logger.warning(ErrorCode.UNSUPPORTED_EVENT.value)
        return
    
    # Construir contexto
    context = _build_context(information, data)
    
    # Determinar si requiere paginación
    enable_pagination = _should_enable_pagination(data)
    
    # Ejecutar función
    if enable_pagination:
        return _execute_with_pagination(func, data, context, information, event)
    else:
        return _execute_without_pagination(func, data, context, information, event)


def _find_event_function(event):
    """Encuentra la función asociada al evento."""
    func = ACTION_MAP.get(event)
    if func:
        return func
    
    if not event.startswith("billing-collect"):
        return
    
    logger.debug(f"Event {event} not found in ACTION_MAP")
    adapted_operation_name = adapt_operation_name(event)
    logger.debug(f"Adapted operation name: {adapted_operation_name}")
    
    if isinstance(adapted_operation_name, Err):
        return None
    
    return ACTION_MAP.get(adapted_operation_name)


def _build_context(information, data):
    """Construye el contexto para la función."""
    context = {
        attr: getattr(information.context, attr)
        for attr in dir(information.context)
        if not attr.startswith("__")
        and not callable(getattr(information.context, attr))
    }
    logger.debug(f"context: {context}")
    
    if _needs_model_data(data):
        _add_model_data_to_context(context, data)
    
    return context


def _needs_model_data(data):
    """Verifica si los datos necesitan información del modelo."""
    return "model_class" in data


def _add_model_data_to_context(context, data):
    """Agrega información del modelo al contexto."""
    logger.debug(f"Needs model data")
    model_class_key = data["model_class"]
    model_class = MODEL_MAP.get(model_class_key)
    repository_class = REPOSITORY_MAP.get(model_class_key, SearchableRepository)
    
    context.update({
        "model_class": model_class, 
        "repository_class": repository_class
    })
    data["model_class"] = model_class
    data["repository_class"] = repository_class


def _should_enable_pagination(data):
    """Determina si se debe habilitar paginación."""
    return (isinstance(data.get("data"), dict) and 
            data["data"].get("pagination_enabled", False))


def _execute_with_pagination(func, data, context, information, event):
    """Ejecuta función con paginación habilitada."""
    page = data.get("data", {}).get("page", 1)
    page_size = data.get("data", {}).get("page_size", 40)
    
    # Ejecutar función
    result_data = _call_function(func, data, context, information, event)
    
    # Procesar datos para paginación
    processed_data = _process_data_for_pagination(result_data)
    if isinstance(processed_data, Err):
        return processed_data
    
    # Aplicar paginación
    serializable_data = make_serializable(processed_data)
    paginated_result = paginateCatalogs(serializable_data, page, page_size)
    
    return Ok(paginated_result)


def _execute_without_pagination(func, data, context, information, event):
    """Ejecuta función sin paginación."""
    logger.debug(f"Executing action {event}")
    response = _call_function(func, data, context, information, event)
    logger.debug(f"Response action: {response}")
    return response


def _call_function(func, data, context, information, event):
    """Llama a la función con los argumentos apropiados."""
    if event in EVENT_TOOLS:
        return func(data, context, information.tools)
    else:
        return func(data, context)


def _process_data_for_pagination(data):
    """Procesa los datos para prepararlos para paginación."""
    if hasattr(data, "__iter__") and not isinstance(data, (str, bytes, dict, list)):
        data = make_serializable(data)
    
    if not isinstance(data, (list, dict)):
        try:
            data = list(data)
        except TypeError:
            return Err(ErrorCode.UNSUPPORTED_EVENT.value)
    
    return data

load_actions_from_directory(directory="actions")
