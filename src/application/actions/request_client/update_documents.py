from json import loads
from copy import deepcopy
from result import Ok

from domain.entity_config import MODEL_MAP
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.repositories.base_repository import BaseRepository

@register_action("billing-collect.integration-request.response.in")
def update_documents(data, context):
    data = loads(data["data"])
    with SessionManager() as session:
        repository = BaseRepository(None, session.session)
        for document in data:

            name_table, content = next(iter(document.items()))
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
    list(repository.UPDATE_DATA(data, data_to_update))
    
   