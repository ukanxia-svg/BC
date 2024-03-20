from result import Ok
from src.domain.utils.constants import Information
from src.application.actions.invoice import invoice
from tests.fixtures.common import context_create, invoice_create

def test_invoice_insert():
    context = context_create("billing-collect-invoice-create-in")
    data_invoice = invoice_create()
    features = Information(data=data_invoice, context=context)
    response = invoice.invoice_created(features.data, context)

    # if isinstance(response, True):
    #     assert response.value
    # else:
    #     assert False, response.error
    raise
    match response:
        case True:
            assert response.value
        case _:
            False



# def test_invoice_list():
#     context = context_create("billing-collect-invoice-list-in")
#     filters = {}
#     response = invoice.invoices_list(filters, context)

#     if isinstance(response, Ok):
#         assert response.value
#     else:
#         assert False, response.error