from result import Ok

from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.utils.data_sanitization_utils import deep_type_to_string 
from domain.repositories.invoice.invoice_repository import InvoiceRepository


@register_action("billing-collect.invoice-list-to-change-pay.search.in")
def get_invoice_list_to_change_pay(data, context):
    with SessionManager() as session:
        invoice_repository = InvoiceRepository(None,session)
        invoice_list = invoice_repository.get_invoice_to_complement()

        invoice_list = deep_type_to_string(invoice_list)

        return Ok(invoice_list)

        

        