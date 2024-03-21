from domain.utils.replace_to_str import replace_to_str

from application.actions.custom_action import register_action
from infrastructure.session_transaction import session_transaction
from result import Ok, Err


@register_action("billing-collect-cat-sansa-rates-search-in")
@session_transaction
def billing_collect_cat_invoice_operation_class_search_in(data, context):
    try:
        session = context["session"]
        repository = context["repository_class"](context["model_class"], session)
        search_query = data.get("data", {}).get("name", "")
        results = repository.perform_search(search_query)
        formatted_results = [replace_to_str(data) for data in results]

        return Ok(formatted_results)

    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
