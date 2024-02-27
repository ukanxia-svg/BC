import os
from enum import Enum
from collections import namedtuple

Information: namedtuple = namedtuple("Information", ["data", "context"])
DB_SECRET_NAME = os.environ["DB_SECRET_NAME"]
TZ = os.environ.get("TZ", "America/Mexico_City")
MAX_ROWS = int(os.environ.get("MAX_ROWS", 50))


class ErrorCode(Enum):
    UNEXPECTED_ERROR = "unexpected_error"
    DB_COMMON_ERROR = "database_common_error"
    UNSUPPORTED_EVENT = "unsupported_event"
