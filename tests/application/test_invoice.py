from result import Ok
from src.domain.utils.constants import Information
from src.application.actions.invoice import invoice
from tests.fixtures.common import context_create, invoice_create

def test_invoice_insert():
    context = {}
    data_invoice = invoice_create()
    features = Information(data=data_invoice, context=context)
    print("222222222222", features, "11111111111")
    response = invoice.invoice_created(features)
    print("4444444444", response, "6666666666")

    if isinstance(response, Ok):
        assert response.value
    else:
        assert False, response.error


# def test_invoice_list():
#     context = context_create("billing-collect-invoice-list-in")
#     filters = {}
#     response = invoice.invoices_list(filters, context)

#     if isinstance(response, Ok):
#         assert response.value
#     else:
#         assert False, response.error