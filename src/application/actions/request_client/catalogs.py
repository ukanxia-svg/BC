from json import loads
from result import Ok, Err

from domain.utils.constants import SCHEMA_BILLING_MONGO
from application.actions.custom_action import register_action
from infrastructure.no_sql_session import NoSQLSessionManager
from domain.repositories.mongo.mongo_manager import MongoManger

@register_action("billing-collect.clients-catalogs.in")
def get_list_of_catalogs(data, context):
    
    filters = context["filters"]
    pagination = context["pagination"]
    query = loads(context["query"])
    
    with NoSQLSessionManager(SCHEMA_BILLING_MONGO) as sessiondb:
        repository_nosql = MongoManger(sessiondb)

        catalog_name = query.get("table")
        if not catalog_name or catalog_name == "":
            return Err("Catalog name is required")
        
        response = repository_nosql.get_list(
            catalog_name,
            filters,
            pagination,
            query.get("fields")
        )

        if response is None:
            return Err("No data found for the specified catalog")

    return Ok(response)