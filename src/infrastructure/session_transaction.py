from infrastructure.session_manager import SessionManager
from functools import wraps


def session_transaction(func):
    @wraps(func)
    def wrapper(entity_data, context):
        with SessionManager() as session_manager:
            context["session"] = session_manager.session
            try:
                result = func(entity_data, context)
                return result
            except Exception as e:
                raise e

    return wrapper
