from uuid import UUID
from sqlmodel import SQLModel
from bson.binary import Binary
from decimal import Decimal
import uuid

def parse_data(data):
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, UUID):
                data[key] = Binary.from_uuid(value)
            elif isinstance(value, Decimal):
                data[key] = float(value)
            elif isinstance(value, SQLModel):
                value = value.model_dump()
                parse_data(value)
                data[key] = value
            elif isinstance(value, dict):
                parse_data(value)
            elif isinstance(value, list):
                [parse_data(item) for item in value]
            elif value is None:
                data[key] = ""
    elif isinstance(data, list):
        [parse_data(item) for item in data]


def is_valid_uuid(val):
    try:
        uuid.UUID(str(val))
        return True
    except ValueError:
        return False