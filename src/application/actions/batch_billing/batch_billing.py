import json

from result import Err, Ok
from application.actions.custom_action import register_action
from domain.utils.build_invoice_data import build_invoice_data
from domain.utils.validation_data import batch_validation
from infrastructure.session_transaction import session_transaction


@register_action("billing-collect.batch-billing.load.in")
@session_transaction
def batch_billing_load(data, context):
    try:
        session = context.get("session")

        errors = []
        data_json = build_invoice_data(data["data"])
        print(data_json,'data_json')
        data_dict = json.loads(data_json)

        batch_validation(session, data_dict, errors)

        print(errors,'errors')
        if errors:
            return Ok(errors)

        return Ok([])
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")