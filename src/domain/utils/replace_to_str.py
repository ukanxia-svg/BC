from datetime import datetime, date, time
import uuid
from decimal import Decimal

def replace_to_str(data):
    return {
        key: (
            str(value)
            if isinstance(value, (uuid.UUID, datetime, date, time, Decimal))
            else replace_none(value)
        )
        for key, value in data.items()
    }

def replace_none(data, replace=""):
    if data is None:
        return replace
    return data
