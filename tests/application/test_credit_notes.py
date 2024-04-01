from tests.fixtures.common import context_create, generate_credit_note
from application.actions.credit import credit_notes
from application.actions.invoice import invoice
from datetime import date
from result import Ok


def test_credit_note_add():
    context = context_create("billing-collect-create-credit-note-in")
    data = generate_credit_note()

    response = credit_notes.create_credit_note(data, context)

    if isinstance(response, Ok):
        assert response.value
    else:
        assert False, response.error


def test_credit_note_search():
    context = context_create("billing-collect-filter-credit-note-in")
    data = {
        "credit_note_folio": "12301",
        "date": "03/05/2024",
        "client_names": "MISAEL J TOVAR,MANUEL ARMORA",
        "client_short_names": "MISAEL",
        "currency": "01266597-ba38-48c6-9ec8-0a983f1b3558",
        "status": "60ddc6da-5c70-46bc-a8d4-8005ec2f70c8",
    }

    response = credit_notes.search_credit_note(data, context)

    if isinstance(response, Ok):
        assert response.value
    else:
        assert False, response.error


def test_non_related_invoices():
    context = context_create("billing-collect-invoice-list-in")
    data = {
        # "customer_ids": "f3eb7f2a-a015-46be-a5f1-ca80ef8ac39a"
        # "company_id": "f4c73379-c66c-4980-a261-dc56e50918ad",
        # "start_date": "20/03/2024"
        # "end_date": ""
        "cat_status_id": "3570f696-f4f6-4a7d-8293-60d7cc5fd22b"
    }

    response = invoice.invoices_list(data, context)

    if isinstance(response, Ok):
        assert response.value
    else:
        assert False, response.error


def test_get_object_ids():
    context = context_create("billing-collect-get-object-status-ids-in")

    response = invoice.get_object_status_ids(context)

    if isinstance(response, Ok):
        assert response.value
    else:
        assert False, response.error
