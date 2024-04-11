from datetime import datetime, date, time
import uuid
from decimal import Decimal


def replace_to_str2(value):
    """Convert a single value to a JSON-serializable format."""
    if isinstance(value, (uuid.UUID, datetime, date, time, Decimal)):
        return str(value)
    elif isinstance(value, dict):
        return {k: replace_to_str2(v) for k, v in value.items()}
    elif isinstance(value, list):
        return [replace_to_str2(v) for v in value]
    elif value is None:
        return None
    else:
        return value


def replace_to_str(data):
    return {
        key: (
            str(value)
            if isinstance(value, uuid.UUID)
            or isinstance(value, datetime)
            or isinstance(value, date)
            or isinstance(value, time)
            or isinstance(value, Decimal)
            else replace_none(value)
        )
        for key, value in data.items()
    }


def replace(data: dict):
    return {key: replace_to_str2(value) for key, value in data.items()}


def replace_none(data, replace=""):
    """Replace None values with a specified value, default is an empty string."""
    return replace if data is None else data
