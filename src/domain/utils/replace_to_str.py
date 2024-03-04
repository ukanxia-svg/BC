import uuid
from datetime import datetime
from decimal import Decimal


def replace_to_str(data):
    return {
        key: (
            str(value)
            if isinstance(value, uuid.UUID)
            or isinstance(value, datetime)
            or isinstance(value, Decimal)
            else value
        )
        for key, value in data.items()
    }
