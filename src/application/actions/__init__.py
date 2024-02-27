import os
import importlib.util
import sys
from domain.entity_config import MODEL_MAP, REPOSITORY_MAP
from .high_level_functions import (
    create_entity,
    get_entity_by_id,
    update_entity,
    delete_entity,
    list_entities,
    get_entity_by,
)
from domain.repositories.base_repository import BaseRepository
from result import Err

from domain.utils.constants import ErrorCode
import logging

logger = logging.getLogger(__name__)

ACTION_MAP = {
    "create_entity": create_entity,
    "get_entity_by_id": get_entity_by_id,
    "update_entity": update_entity,
    "delete_entity": delete_entity,
    "list_entity": list_entities,
    "get_entity_by": get_entity_by,
}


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

            for attribute_name in dir(module):
                attribute = getattr(module, attribute_name)
                if callable(attribute) and attribute_name not in ACTION_MAP:
                    ACTION_MAP[attribute_name] = attribute


def adapt_operation_name(operation_name):
    for base_operation in ACTION_MAP.keys():
        if operation_name.startswith(base_operation):
            return base_operation
    return operation_name


def call(information):
    event = information.context.event
    operation_name = adapt_operation_name(event)
    data = information.data

    needs_model_data = "model_class" in data

    context = {"email": information.context.email, "event": information.context.event}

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
            response = func(entity_data=data, context=context)
            return response
        except Exception as e:
            return Err(f"Error: {e}")
    else:
        return Err(ErrorCode.UNSUPPORTED_EVENT.value)


load_actions_from_directory(directory="actions")
