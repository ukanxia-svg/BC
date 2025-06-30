from datetime import datetime, date, time
import uuid
from decimal import Decimal
from collections.abc import Mapping, Iterable


def make_payload_serializable(data):
    if isinstance(data, Decimal):
        return float(data)
    elif isinstance(data, (uuid.UUID, datetime, date, time)):
        return str(data)
    elif isinstance(data, bool):
        return data
    elif isinstance(data, Mapping):
        return {make_payload_serializable(key): make_payload_serializable(value) for key, value in data.items()}
    elif isinstance(data, Iterable) and not isinstance(data, (str, bytes)):
        return type(data)(make_payload_serializable(item) for item in data)
    else:
        return data
