from domain.utils.constants import Information
from tests.fixtures.common import context_create, generate_credit_note
from application.actions.credit import credit_notes

def test_credit_note_add():
    context = context_create("billing-collect-create-credit-note-in")
    data = generate_credit_note()

    response = credit_notes.create_credit_note(data, context)

    print("Response: ", data)
    assert False

def test_credit_note_search():
    context = context_create("billing-collect-filter-credit-note-in")
    data = None

    response = credit_notes.search_credit_note(data, context)
    
    assert True