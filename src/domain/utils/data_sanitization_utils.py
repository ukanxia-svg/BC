import uuid
from decimal import Decimal
from num2words import num2words
from sqlmodel import SQLModel
from datetime import datetime, date, time
from collections.abc import Mapping, Iterable
from sqlalchemy.engine.row import Row


def deep_type_to_string(data, replace=""):
    """Recursively convert certain types to strings and sanitize nulls in a data structure."""

    # Handle SQLAlchemy Row objects
    if isinstance(data, Row):
        data = dict(data._mapping)  # Convert Row to dictionary
        return {key: deep_type_to_string(value, replace) for key, value in data.items()}

    # Handle UUID, DateTime, Decimal and other types
    if isinstance(data, uuid.UUID):
        return str(data)
    elif isinstance(data, (datetime, date, time)):
        return str(data)
    elif isinstance(data, Decimal):
        return str(data)  # Convert Decimal to float for JSON compatibility
    elif isinstance(data, (int, float)):
        return str(data)  # No conversion for int and float

    # Handle SQLModel objects by converting them to a dictionary
    elif isinstance(data, SQLModel):
        return {
            key: deep_type_to_string(value, replace)
            for key, value in data.model_dump().items()
        }

    # Handle mapping types like dict
    elif isinstance(data, Mapping):
        return {key: deep_type_to_string(value, replace) for key, value in data.items()}

    # Handle iterable types (but not strings or bytes)
    elif isinstance(data, Iterable) and not isinstance(data, (str, bytes)):
        return type(data)(deep_type_to_string(item, replace) for item in data)

    # Handle bytes (potential UUID)
    elif isinstance(data, bytes):
        try:
            return str(uuid.UUID(bytes=data))
        except ValueError:
            return str(data)

    # Fallback to sanitizing None values
    return sanitize_null_values(data, replace)


def sanitize_null_values(data, replace=""):
    """Replace None values with a specified value, default is an empty string."""
    return replace if data is None else data


def formattedStartEndDate(start_date: str = "", end_date: str = ""):
    """Convert start and end dates from DD/MM/YYYY format to a timestamp with Y-m-d H:i:s."""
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
    """Sanitize a list of objects, converting their attributes to string where necessary."""
    results = []
    for _ in props:
        # Check if the object has _fields (like namedtuples)
        if hasattr(_, "_fields"):
            result = {
                column: deep_type_to_string(getattr(_, column, None), replace)
                for column in _._fields
            }
        # Check if the object has a __dict__ (like typical objects)
        elif hasattr(_, "__dict__"):
            result = {
                column: deep_type_to_string(value, replace)
                for column, value in _.__dict__.items()
            }
        else:
            # Fallback for any other type
            result = deep_type_to_string(_, replace)
        results.append(result)

    return results


def float_to_amount_string(number):
    if type(number) == float:
        amount = str(number).split(".")
        if float(amount[1]) == 0:
            return f"{num2words(amount[0], lang='es')}".upper()

        return f"{num2words(amount[0], lang='es', )} punto {num2words(amount[1], lang='es')}".upper()

    return number
