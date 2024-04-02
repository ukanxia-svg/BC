import os
from enum import Enum
from collections import namedtuple

Information: namedtuple = namedtuple("Information", ["data", "context"])
DB_SECRET_NAME = os.environ["DB_SECRET_NAME"]

TZ = os.environ.get("TZ", "America/Mexico_City")
MAX_ROWS = int(os.environ.get("MAX_ROWS", 50))

SCHEMA_BILLING = "BILLING-COLLECT"

class ErrorCode(Enum):
    UNEXPECTED_ERROR = "unexpected_error"
    DB_COMMON_ERROR = "database_common_error"
    UNSUPPORTED_EVENT = "unsupported_event"

    INVALID_DATA = "invalid_data"
    EVENT_NOT_FOUND = "event_not_found"
    NOT_VALID_BANK = "bank_not_found"
    INTERNAL_ERROR = "internal_error"
    WITHOUT_INFORMATION = "without_information"
    ATTRIBUTE_NOT_FOUND = "attribute not found"
    NOT_VALID_CUENTA_TERCERO = "node cuenta terceros is not valid"
    NOT_VALID_INVOICE_CLASSIFICATION = "node invoice classification is not valid"

class ActionTypes(Enum):
    CREDIT_NOTES_SEARCH = "credit_notes_search"