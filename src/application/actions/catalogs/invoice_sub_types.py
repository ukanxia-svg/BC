from application.actions.custom_action import register_action
from infrastructure.session_transaction import session_transaction
from result import Ok, Err
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.repositories.catalogs.cat_invoice_subcategories_repository import (
    CatInvoiceSubTypesRepository,
)
from domain.utils.replace_to_str import replace_to_str


@register_action("list_entity_invoice_sub_types")
@session_transaction
def get_payment_list_example(data, context):
    try:
        session = context["session"]
        repository = CatInvoiceSubTypesRepository(CatInvoiceSubTypes, session)
        results = repository.get_subtypes_with_type_name()

        formatted_results = [
            replace_to_str(
                {column: getattr(result, column) for column in result._fields}
            )
            for result in results
        ]

        return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("search_entity_invoice_sub_types")
@session_transaction
def get_payment_list_example(data, context):
    try:
        session = context["session"]
        repository = CatInvoiceSubTypesRepository(CatInvoiceSubTypes, session)
        search_query = data["data"].get("name")
        if search_query:
            results = repository.search_subtypes_with_type_name(search_query)
        else:
            results = repository.get_subtypes_with_type_name()

        formatted_results = [
            replace_to_str(
                {column: getattr(result, column) for column in result._fields}
            )
            for result in results
        ]

        return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
