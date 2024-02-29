import os
import importlib.util
import sys
from domain.entity_config import MODEL_MAP, REPOSITORY_MAP
from .custom_action import ACTION_MAP
from domain.repositories.base_repository import BaseRepository
from result import Err

from domain.utils.constants import ErrorCode
import logging

logger = logging.getLogger(__name__)


def load_actions_from_directory(
    directory="actions", exclude_files=["__init__.py", "high_level_functions.py"]
):
    src_directory = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    directory = os.path.join(src_directory, directory)

    for filename in os.listdir(directory):
        if filename.endswith(".py") and filename not in exclude_files:
            filepath = os.path.join(directory, filename)
            module_name = filename[:-3]
            spec = importlib.util.spec_from_file_location(module_name, filepath)
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)


operation_name_cache = {}


def adapt_operation_name(operation_name):

    if operation_name in operation_name_cache:
        return operation_name_cache[operation_name]

    for base_operation in ACTION_MAP.keys():
        if operation_name.startswith(base_operation):
            operation_name_cache[operation_name] = base_operation
            return base_operation

    error_result = Err(ErrorCode.UNSUPPORTED_EVENT.value)
    operation_name_cache[operation_name] = error_result
    return error_result


def call(information):
    event = information.context.event
    operation_name = adapt_operation_name(event)
    data = information.data

    needs_model_data = "model_class" in data

    context = {
        attr: getattr(information.context, attr)
        for attr in dir(information.context)
        if not attr.startswith("__")
        and not callable(getattr(information.context, attr))
    }

    if needs_model_data:
        model_class_key = data["model_class"]
        model_class = MODEL_MAP[model_class_key]
        repository_class = REPOSITORY_MAP.get(model_class_key, BaseRepository)
        context.update(
            {"model_class": model_class, "repository_class": repository_class}
        )
        data["model_class"] = model_class
        data["repository_class"] = repository_class

    if operation_name in ACTION_MAP:
        try:
            func = ACTION_MAP[operation_name]
            response = func(data, context)
            return response
        except Exception as e:
            return Err(f"Error: {e}")
    else:
        return Err(ErrorCode.UNSUPPORTED_EVENT.value)


load_actions_from_directory(directory="actions")
