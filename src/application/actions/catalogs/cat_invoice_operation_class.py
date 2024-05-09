from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.replace_to_str import replace_to_str

from application.actions.custom_action import register_action
from infrastructure.session_transaction import session_transaction
from result import Ok, Err
from domain.entities.catalogs.cat_documents_type import CatDocumentsType
from domain.repositories.catalogs.cat_invoice_operation_class_repository import (
    CatInvoiceOperationClassRepository,
)


@register_action("billing-collect.cat-invoice-operation-class.search.in")
@session_transaction
def search_entity_cat_invoice_operation_class(data, context):
    try:
        session = context["session"]
        repository = CatInvoiceOperationClassRepository(CatDocumentsType, session)
        search_query = data.get("data", {}).get("name", "")

        results = repository.search_invoice_operation_class_with_status(search_query)

        formatted_results = []
        for result in results:
            result_dict = {
                column: getattr(result, column, None) for column in result._fields
            }
            formatted_results.append(result_dict)

        return Ok(deep_type_to_string(formatted_results))
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
