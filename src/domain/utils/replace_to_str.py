from datetime import datetime, date, time
import uuid
from decimal import Decimal
from collections.abc import Mapping, Iterable
from result import Err


def replace_to_str(data):
    """Recursively convert certain types to strings in a data structure."""
    if isinstance(data, (uuid.UUID, datetime, date, time, Decimal, bool)):
        return str(data)
    elif isinstance(data, Mapping):
        return {key: replace_to_str(value) for key, value in data.items()}
    elif isinstance(data, Iterable) and not isinstance(data, (str, bytes)):
        return type(data)(replace_to_str(item) for item in data)
    else:
        return replace_none(data)


def replace_none(data, replace=""):
    """Replace None or empty string values with a specified value."""
    return replace if data is None or data == "" else data

#Funcion para convertir valores en UUID
def to_uuid(value):
    if value and not isinstance(value, uuid.UUID):
        try:
            return uuid.UUID(str(value))
        except ValueError:
            pass
    return value 

#Funcion para convertitr UUID en String
def convert_uuids_to_str(obj):
    if isinstance(obj, dict):
        return {k: convert_uuids_to_str(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_uuids_to_str(i) for i in obj]
    elif isinstance(obj, uuid.UUID):
        return str(obj)
    else:
        return obj

def transform_result(results):
    result_list = [
        replace_to_str({column: getattr(result, column) for column in result._fields})
        for result in results
    ]
    return next(iter(result_list), None)

def is_empty(value):
    return value in ("", None)

def check_required_fields(data_dict, required_fields):
    for field in required_fields:
        if is_empty(data_dict.get(field)):
            return Err(f"El campo '{field}' está vacío y es requerido")
    return True
