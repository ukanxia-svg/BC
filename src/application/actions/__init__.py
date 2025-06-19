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
        if filename not in exclude_files:
            module_name = filename[:-3]
            spec = importlib.util.spec_from_file_location(module_name, str(filepath))
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)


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
    enable_pagination = False
    logger.debug(f"call event: {event}, data: {data}")
    func = ACTION_MAP.get(event)
    if not func:
        logger.debug(f"Event {event} not found in ACTION_MAP")
        adapted_operation_name = adapt_operation_name(event)
        logger.debug(f"Adapted operation name: {adapted_operation_name}")
        func = ACTION_MAP.get(adapted_operation_name)

    needs_model_data = "model_class" in data

    context = {
        attr: getattr(information.context, attr)
        for attr in dir(information.context)
        if not attr.startswith("__")
        and not callable(getattr(information.context, attr))
    }
    logger.debug(f"context: {context}")

    if needs_model_data:
        logger.debug(f"Needs model data")
        model_class_key = data["model_class"]
        model_class = MODEL_MAP.get(model_class_key)
        repository_class = REPOSITORY_MAP.get(model_class_key, SearchableRepository)
        context.update(
            {"model_class": model_class, "repository_class": repository_class}
        )
        data["model_class"] = model_class
        data["repository_class"] = repository_class
    
        enable_pagination = isinstance(data.get("data"), dict) and data["data"].get("pagination_enabled", False)

    if func:
        try:
            if enable_pagination:
                page = data.get("data", {}).get("page", 1)
                page_size = data.get("data", {}).get("page_size", 40)
                
                if event in EVENT_TOOLS:
                    data =  func(data, context, information.tools)
                else: 
                    data = func(data, context)
                
                if hasattr(data, "__iter__") and not isinstance(data, (str, bytes, dict, list)):
                    data = make_serializable(data)
                
                if not isinstance(data, (list, dict)):
                    try:
                        data = list(data)
                    except TypeError:
                        return Err(ErrorCode.UNSUPPORTED_EVENT.value)
                
                serializable_data = make_serializable(data)
                
                paginated_result = paginateCatalogs(serializable_data, page, page_size)
                return Ok(paginated_result)

            else:
                logger.debug(f"Executing action {event}")
                if event in EVENT_TOOLS:
                    response =  func(data, context, information.tools)
                else:
                    response = func(data, context)
                logger.debug(f"Response action: {response}")
                return response
        except Exception as e:
            logger.error(f"Error executing action {event}: {e}", exc_info=True)
            return Err(f"Error: {e}")
    else:
        logger.warning(f"Unsupported event: {event}")
        return Err(ErrorCode.UNSUPPORTED_EVENT.value)


load_actions_from_directory(directory="actions")
