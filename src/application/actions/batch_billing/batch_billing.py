import json

from result import Err, Ok
from application.actions.custom_action import register_action
from domain.utils.batch_billing.build_invoice.build_with_id_invoices import build_with_id_invoices
from domain.utils.batch_billing.extract.extract_info import build_invoices
from domain.utils.build_invoice import build_invoice_data
from domain.utils.response_message import OkMessage
from domain.utils.validation_batch import batch_validation
from infrastructure.session_transaction import session_transaction
from application.actions.invoice.invoice import process_invoice_data

@register_action("billing-collect.batch-billing.load.in")
@session_transaction
def batch_billing_load(data, context):
    try:
        session = context.get("session")
        errors = []

        data_dict = json.loads(json.dumps(data))
        batch_validation(session, data_dict["data"], errors)

        if errors:
            return Ok(errors)

        return Ok([])
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.batch-billing.build.in")
@session_transaction
def batch_billing_build(data, context):
    try:
        session = context.get("session")
        data_dict = json.loads(json.dumps(data))
        errors = []
        errors, data2 = build_invoices(session, json.loads(build_invoice_data(data_dict["data"])), errors)


        # build_invoices(session, json.loads(build_invoice_data(data_dict["data"])), errors)
        # build_invoices(session, build_with_id_invoices(), errors)

        result = process_invoice_data(data2, context)
        if isinstance(result, Err):
            return result

        return Ok(OkMessage.SUCCESSFUL_OPERATION.value)

    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
