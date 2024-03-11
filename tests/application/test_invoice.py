from src.domain.utils import constants
from src.application.actions import call
from src.application.actions.invoice import invoice
from result import Ok, Err
from src.domain.utils.constants import Information

import uuid

from tests.fixtures.common import context_create, invoice_create

def test_invoice_insert():
    print("inicia test de inserción")
    context = context_create("billing-collect-invoice-create-in")
    data_invoice = invoice_create()
    features = Information(data=data_invoice, context=context)
    response = invoice.invoice_created(features)

    match response:
        case Ok(result):
            print(result)
        case Err(e):
            print(e)
    

def test_invoice_list():
    context = context_create("billing-collect-invoice-list-in")
    filters = {}
    response = invoice.invoices_list(filters, context)
 
    match response:
        case Ok(result):
            print(result)
        case Err(e):
            print(e)
            raise ""
            assert False, e    
