from domain.utils.constants import Information
from tests.fixtures.common import context_create, generate_credit_note
from application.actions.credit import credit_notes
from datetime import date

""" def test_credit_note_add():
    context = context_create("billing-collect-create-credit-note-in")
    data = generate_credit_note()

    response = credit_notes.create_credit_note(data, context)

    assert True """

def test_credit_note_search():
    context = context_create("billing-collect-filter-credit-note-in")
    data = {
        #"credit_note_folio": "12301",
        #"date": date(2024, 3, 5),
        "client": "MISAEL J TOVAR"
    }

    response = credit_notes.search_credit_note(data, context)

    assert False