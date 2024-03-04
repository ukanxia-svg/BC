from application.actions.high_level_functions import (
    create_entity,
    get_entity_by_id,
    update_entity,
    delete_entity,
    list_entities,
    get_entity_by,
    search_entities,
)

ACTION_MAP = {
    "create_entity": create_entity,
    "get_entity_by_id": get_entity_by_id,
    "update_entity": update_entity,
    "delete_entity": delete_entity,
    "list_entity": list_entities,
    "get_entity_by": get_entity_by,
    "search_entity": search_entities,
}


def register_action(name=None):
    if name is None:
        raise ValueError("Action name must be provided")

    def decorator(func):
        if name in ACTION_MAP:
            raise ValueError(f"Action '{name}' is already registered")
        ACTION_MAP[name] = func
        return func

    return decorator
