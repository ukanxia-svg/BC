from sqlalchemy.engine.row import Row
from sqlalchemy.inspection import inspect


def object_as_dict(obj):
    if hasattr(obj, "dict"):
        return obj.dict()
    elif isinstance(obj, dict):
        return obj
    else:
        return {}
