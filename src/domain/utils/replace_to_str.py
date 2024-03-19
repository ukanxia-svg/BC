import uuid
from datetime import datetime, time
from decimal import Decimal


def replace_to_str(data):
    return {
        key: (
            str(value)
            if isinstance(value, uuid.UUID)
            or isinstance(value, datetime)
            or isinstance(value, time)
            or isinstance(value, Decimal)
            else replace_none(value)
        )
        for key, value in data.items()
    }

def replace_none(data, replace = ""):
    if data is None:
        return replace
    else: 
        return data