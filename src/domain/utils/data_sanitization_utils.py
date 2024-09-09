import uuid
from decimal import Decimal
from sqlmodel import SQLModel
from datetime import datetime, date, time
from collections.abc import Mapping, Iterable
from sqlalchemy.engine.row import Row


def deep_type_to_string(data):
    """Recursively convert certain types to strings and sanitize nulls in a data structure."""    
    if hasattr(data, "to_dict"):
        data = data.to_dict()

    if isinstance(data, Row):
        data = dict(data._mapping)  # Conviertes el objeto Row a dict
        return {key: deep_type_to_string(value) for key, value in data.items()}
    

    if isinstance(data, uuid.UUID):
        return str(data)
    elif isinstance(data, (datetime, date, time)):
        return str(data)
    elif isinstance(data, Decimal):
        return float(data)
    
    elif isinstance(data, (int, float)):
        return data
    
    elif isinstance(data, SQLModel):
        return {key: deep_type_to_string(value) for key, value in data.model_dump().items()}
    
    elif isinstance(data, Mapping):
        return {key: deep_type_to_string(value) for key, value in data.items()}
    
    elif isinstance(data, Iterable) and not isinstance(data, (str, bytes)):
        return type(data)(deep_type_to_string(item) for item in data)
    
    elif isinstance(data, bytes):
        return str(uuid.UUID(bytes=data))
    
    else:
        return sanitize_null_values(data)

def sanitize_null_values(data, replace=""):
    """Replace None values with a specified value, default is an empty string."""
    return replace if data is None else data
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


def sanatize_data(props):
    results = []
    for _ in props:
        result = {column: getattr(_, column, None) for column in _._fields}
        results.append(result)

    return results


