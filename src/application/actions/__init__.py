from datetime import datetime
import json
import os
import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict, List
import uuid
from domain.entity_config import MODEL_MAP, REPOSITORY_MAP
from domain.repositories.SearchableRepository import SearchableRepository
from .custom_action import ACTION_MAP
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

def make_serializable(obj: Any):
    if isinstance(obj, datetime):
        return obj.isoformat()
    elif isinstance(obj, uuid.UUID):
        return str(obj) 
    elif isinstance(obj, list):
        return [make_serializable(item) for item in obj]
    elif isinstance(obj, dict):
        return {key: make_serializable(value) for key, value in obj.items()}
    else:
        return obj  

def paginate(data: List[Dict], page: int, page_size: int):
    if len(data) == 1 and isinstance(data[0], list):
        data = data[0]
    total_items = len(data)
    start_index = (page - 1) * page_size
    end_index = start_index + page_size
    paginated_data = data[start_index:end_index]
    return {
        "page": page,
        "page_size": page_size,
        "total_items": total_items,
        "data": paginated_data,
    }


def call(information):
    event = information.context.event
    data = information.data
    
    enable_pagination = data.get("data", {}).get("pagination_enabled")
    page = data.get("page", 1)
    page_size = data.get("page_size", 40)

    func = ACTION_MAP.get(event)
    if not func:
        adapted_operation_name = adapt_operation_name(event)
        func = ACTION_MAP.get(adapted_operation_name)

    needs_model_data = "model_class" in data

    context = {
        attr: getattr(information.context, attr)
        for attr in dir(information.context)
        if not attr.startswith("__")
        and not callable(getattr(information.context, attr))
    }
    
    if needs_model_data:
        model_class_key = data["model_class"]
        model_class = MODEL_MAP.get(model_class_key)
        repository_class = REPOSITORY_MAP.get(model_class_key, SearchableRepository)
        context.update(
            {"model_class": model_class, "repository_class": repository_class}
        )
        data["model_class"] = model_class
        data["repository_class"] = repository_class

    if func:
        try:
            if enable_pagination:
                data = func(data, context)
                
                if hasattr(data, "__iter__") and not isinstance(data, (str, bytes, dict, list)):
                    data = make_serializable(data)
                
                if not isinstance(data, (list, dict)):
                    try:
                        data = list(data)
                    except TypeError:
                        return Err(ErrorCode.UNSUPPORTED_EVENT.value)
                
                serializable_data = make_serializable(data)

                paginated_result = paginate(serializable_data, page, page_size)
                return Ok(paginated_result)
            else:
                response = func(data, context)
                return response
            
        except Exception as e:
            logger.error(f"Error executing action {event}: {e}", exc_info=True)
            return Err(f"Error: {e}")
    else:
        logger.warn(f"Unsupported event: {event}")
        return Err(ErrorCode.UNSUPPORTED_EVENT.value)


load_actions_from_directory(directory="actions")
