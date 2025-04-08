from datetime import datetime, date, time
import uuid
from decimal import Decimal
from collections.abc import Mapping, Iterable


def replace_to_str(data):
    """Recursively convert certain types to strings in a data structure, except Decimals which become floats."""
    if isinstance(data, Decimal):
        return float(data)
    elif isinstance(data, (uuid.UUID, datetime, date, time, bool)):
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
