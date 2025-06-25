from datetime import datetime
from decimal import Decimal

def json_serialize(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return str(obj)

    return str(obj)