from result import Ok, Err
from application.actions.custom_action import register_action
from domain.utils.validation_data import batch_validation
from infrastructure.session_transaction import session_transaction


@register_action("billing-collect.batch-billing.load.in")
@session_transaction
def batch_billing_load(data, context):
    try:
        session = context.get("session")

        errores = []

        batch_validation(session, data, errores)

        if errores:
            error_message = "; ".join(filter(None, errores))
            return Err(error_message)

        return Ok([])
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
