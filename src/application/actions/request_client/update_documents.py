import pendulum
from json import loads
from copy import deepcopy
from result import Ok, Err

from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.repositories.base_repository import BaseRepository
from domain.entity_config import MODEL_MAP, GLOBAL_INTEGRATION_EVENTS

get_first_valid = lambda d: next(
    ((k, v) for k, v in d.items() if k not in ("result", "description"))
    )

@register_action("billing-collect.integration-request.response.in")
def update_documents(data, context):
    if not "data" in data:
        return Err("Empty data received")
    
    data = loads(data["data"])
    event = data.pop("event", None)
    
    if event not in GLOBAL_INTEGRATION_EVENTS:
        return Ok("Event does not need to be processed")
    
    main_table, documents = get_first_valid(data)
    
    with SessionManager() as session:
        repository = BaseRepository(None, session.session)

        if isinstance(documents, list):
            errors = []
            for document in documents:
                response = process_insert_external_id(document, repository, main_table)
                if response.is_err():
                    errors.append(response.value)

            if errors:
                response = Err(
                    f"Some documents failed to update ({len(errors)} errors): {errors}"
                )
        else:
            response = process_insert_external_id(documents, repository, main_table)
        
    return response
         
def process_insert_external_id(data, repository, main_table):
    try:
        
        lists, list_of_dictionary = grouping_nodes_for_type(data)

        update_tables(repository, data, main_table)
        def process_collection(collection):
            for item in collection:
                table_name, table_content = next(iter(item.items()))
                update_tables(repository, table_content, table_name)

        if lists:
            process_collection(lists)
        if list_of_dictionary:
            process_collection(list_of_dictionary)

        return Ok("Update Complete")
    except Exception as e:
        return Err(f"{e}")

def grouping_nodes_for_type(d:dict):
    lists = []
    list_of_dictionary =[]
    d_copy = deepcopy(d)
    for k, v in d_copy.items():
        if isinstance(v, list):
            lists.append({k:d.pop(k)})
        elif isinstance(v, dict):
            list_of_dictionary.append({k:d.pop(k)})
    return lists, list_of_dictionary


def update_tables(repository:BaseRepository, data:dict, name_table):

    if isinstance(data, list):
        for item in data:
            update_tables(repository, item, name_table)
        return
    
    uuid = data.pop("uuid")
    if not uuid:
        return
    table = MODEL_MAP[name_table]
    data_to_update = repository.get_data_by_id(table, uuid)
    if data_to_update:
        data_to_update.updated_at = pendulum.now(TZ)
        list(repository.UPDATE_DATA(data, data_to_update))
    else:
        raise Exception(f"Document of {name_table} with uuid {uuid} not found")
    
   