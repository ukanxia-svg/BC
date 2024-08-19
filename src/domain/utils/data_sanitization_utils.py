from datetime import datetime, date, time
import uuid
from decimal import Decimal
from collections.abc import Mapping, Iterable

def deep_type_to_string(data, replace=""):
    """Recursively convert certain types to strings and sanitize nulls in a data structure."""
    if hasattr(data, "to_dict"):
        data = data.to_dict()

    if isinstance(data, uuid.UUID):
        return str(data)
    elif isinstance(data, (datetime, date, time, Decimal)):
        return str(data)
    elif isinstance(data, int):
        if not isinstance(data, bool):  # Ensure that bools are not treated as ints
            return str(data)
        return data
    elif isinstance(data, Mapping):
        return {key: deep_type_to_string(value, replace) for key, value in data.items()}
    elif isinstance(data, Iterable) and not isinstance(data, (str, bytes)):
        return type(data)(deep_type_to_string(item, replace) for item in data)
    else:
        return sanitize_null_values(data, replace)

def sanitize_null_values(data, replace=""):
    """Replace None values with a specified value, default is an empty string."""
    return replace if data is None else data

def formattedStartEndDate(start_date: str = "", end_date: str = ""):
    old_format = "%d/%m/%Y"
    starting = None
    ending = None

    if start_date:
        d_start = datetime.strptime(start_date, old_format)
        starting = d_start.strftime("%Y-%m-%d")
        starting = f"{starting} 00:00:00"

    if end_date:
        d_end = datetime.strptime(end_date, old_format)
        ending = d_end.strftime("%Y-%m-%d")
        ending = f"{ending} 23:59:59"

    return starting, ending

def sanatize_data(props, replace=""):
    results = []
    for _ in props:
        if hasattr(_, "_fields"):
            result = {
                column: deep_type_to_string(getattr(_, column, None), replace)
                for column in _._fields
            }
        elif hasattr(_, "__dict__"):
            result = {
                column: deep_type_to_string(value, replace)
                for column, value in _.__dict__.items()
            }
        else:
            result = deep_type_to_string(_, replace)
        results.append(result)

    return results
