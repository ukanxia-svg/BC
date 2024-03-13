from result import Ok, Err
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action

from domain.entities.credit.credit import CreditNote
from domain.repositories.credit.credit import CreditNoteRepository

@register_action("billing-collect-create-credit-note-in")
def create_credit_note(data, context):
    credit_note = CreditNote(**data)

    with SessionManager() as session_manager:
        credit_note_repository = CreditNoteRepository(session_manager)
        credit_note_repository.credit_note_add(credit_note)

    return Ok("Credit note created successfully")