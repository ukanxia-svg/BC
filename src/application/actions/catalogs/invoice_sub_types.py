from application.actions.custom_action import register_action
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_transaction import session_transaction
from result import Ok, Err


@register_action("billing-collect.invoice-sub-types.search.in")
@session_transaction
def get_payment_list_example(data, context):
    try:
        session = context["session"]
        repository = context["repository_class"](context["model_class"], session)
        search_query = data.get("data", {}).get("name", "")
        return Ok(deep_type_to_string(repository.perform_search(search_query)))

    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
