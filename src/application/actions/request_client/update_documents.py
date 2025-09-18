from json import loads
from copy import deepcopy
from result import Ok, Err
import pendulum

from domain.entity_config import MODEL_MAP, GLOBAL_INTEGRATION_EVENTS
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.repositories.base_repository import BaseRepository
from domain.utils.constants import TZ

@register_action("billing-collect.integration-request.response.in")
def update_documents(data, context):
    if not data:
        return Err("Empty data received")
    data = loads(data["data"])
    event = data.pop("event", None)
    if event not in GLOBAL_INTEGRATION_EVENTS:
        return Ok("Event does not need to be processed")
    
    with SessionManager() as session:
        repository = BaseRepository(None, session.session)

        if "data" in data and isinstance(data["data"], list):
            errors = []
            for document in data["data"]:
                response = process_insert_external_id(document, repository)
                if response.is_err():
                    errors.append(response.value)

            if errors:
                response = Err(
                    f"Some documents failed to update ({len(errors)} errors): {errors}"
                )
        else:
            response = process_insert_external_id(data, repository)
        
    return response
         
def process_insert_external_id(data, repository):
    try:
        name_table, content = next(iter(data.items()))
        lists, list_of_dictionary = grouping_nodes_for_type(content)

        update_tables(repository, content, name_table)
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
    table = MODEL_MAP[name_table]
    data_to_update = repository.get_data_by_id(table, uuid)
    if data_to_update:
        data_to_update.updated_at = pendulum.now(TZ)
        list(repository.UPDATE_DATA(data, data_to_update))
    else:
        raise Exception(f"Document of {name_table} with uuid {uuid} not found")
    
   