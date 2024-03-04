from application.actions.custom_action import register_action
from infrastructure.session_transaction import session_transaction
from result import Ok, Err
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.repositories.catalogs.cat_invoice_subcategories_repository import (
    CatInvoiceSubTypesRepository,
)
import uuid
from datetime import datetime


@register_action("list_entity_invoice_sub_types")
@session_transaction
def get_payment_list_example(data, context):
    try:

        session = context["session"]

        repository = CatInvoiceSubTypesRepository(CatInvoiceSubTypes, session)

        results = repository.get_subtypes_with_type_name()

        formatted_results = []
        for result in results:
            result_dict = {column: getattr(result, column) for column in result._fields}
            for key, value in result_dict.items():
                if isinstance(value, uuid.UUID):
                    result_dict[key] = str(value)
                elif isinstance(value, datetime):
                    result_dict[key] = value.isoformat()
            formatted_results.append(result_dict)

        return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
