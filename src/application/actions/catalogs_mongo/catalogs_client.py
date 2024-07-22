from result import Ok

from domain.utils.constants import SCHEMA_BILLING
from application.actions.custom_action import register_action
from infrastructure.no_sql_session import NoSQLSessionManager
from domain.repositories.mongo.mongo_manager import MongoManger


@register_action("billing-collect.cat_metodopago_sat.list.in")
def exponer_catalogo(data, context):
    with NoSQLSessionManager(SCHEMA_BILLING) as session:
        repository = MongoManger(session)

        response = repository.get_list(
            "cat_metodopago_sat",
            context["query"],
            context["filters"],
            context["pagination"]
            )
    
        return Ok(response)
    

@register_action("billing-collect.cat_formapago_sat.list.in")
def exponer_catalogo(data, context):
    with NoSQLSessionManager(SCHEMA_BILLING) as session:
        repository = MongoManger(session)

        response = repository.get_list(
            "cat_formapago_sat",
            context["query"],
            context["filters"],
            context["pagination"]
            )
    
        return Ok(response)


@register_action("billing-collect.cat_usocfdi_sat.list.in")
def exponer_catalogo(data, context):
    with NoSQLSessionManager(SCHEMA_BILLING) as session:
        repository = MongoManger(session)

        response = repository.get_list(
            "cat_usocfdi_sat",
            context["query"],
            context["filters"],
            context["pagination"]
            )
    
        return Ok(response)



@register_action("billing-collect.cat_moneda_sat.list.in")
def exponer_catalogo(data, context):
    with NoSQLSessionManager(SCHEMA_BILLING) as session:
        repository = MongoManger(session)

        response = repository.get_list(
            "cat_moneda_sat",
            context["query"],
            context["filters"],
            context["pagination"]
            )
    
        return Ok(response)



@register_action("billing-collect.cat_productos_servicios_sat.list.in")
def exponer_catalogo(data, context):
    with NoSQLSessionManager(SCHEMA_BILLING) as session:
        repository = MongoManger(session)

        response = repository.get_list(
            "cat_productos_servicios_sat",
            context["query"],
            context["filters"],
            context["pagination"]
            )
    
        return Ok(response)



@register_action("billing-collect.cat_taxes.list.in")
def exponer_catalogo(data, context):
    with NoSQLSessionManager(SCHEMA_BILLING) as session:
        repository = MongoManger(session)

        response = repository.get_list(
            "cat_taxes",
            context["query"],
            context["filters"],
            context["pagination"]
            )
    
        return Ok(response)


@register_action("billing-collect.companies.list.in")
def exponer_catalogo(data, context):
    with NoSQLSessionManager(SCHEMA_BILLING) as session:
        repository = MongoManger(session)

        response = repository.get_list(
            "companies",
            context["query"],
            context["filters"],
            context["pagination"]
            )
    
        return Ok(response)
    

