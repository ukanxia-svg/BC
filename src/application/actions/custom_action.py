from application.actions.high_level_functions import (
    create_entity,
    get_entity_by_id,
    update_entity,
    delete_entity,
    get_entity_by,
    search_entities,
)

ACTION_MAP = {
    "create.in": create_entity,
    "get_entity_by_id": get_entity_by_id,
    "update.in": update_entity,
    "delete.in": delete_entity,
    "get-by.in": get_entity_by,
    "search.in": search_entities,
}


def register_action(name=None):
    if name is None:
        raise ValueError("Action name must be provided")

    def decorator(func):
        if name in ACTION_MAP:
            # Opción para eliminar la acción previa
            del ACTION_MAP[name]
        ACTION_MAP[name] = func
        return func

    return decorator
