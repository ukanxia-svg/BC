from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.filter import FilterPromissoryNote
from domain.repositories.promissory_note.promissorynotes_repository import (
    PromissoryNoteRepository,
)
from infrastructure.session_manager import SessionManager
from infrastructure.session_transaction import session_transaction


@register_action("billing-collect.promissory_notes.search.in")
def promissory_note_list(data, context):
    try:

        with SessionManager() as session_manager:
            print(
                "-----------------------------------------------------------------------"
            )
            print("filter_promissory_note")
            print(data)
            filter_promissory_note = FilterPromissoryNote(**data)

            promissory_note = PromissoryNoteRepository(
                session_manager
            ).promissory_note_list(filter_promissory_note)

            if not promissory_note:
                return Ok([])
            return Ok(promissory_note)
    except Exception as e:
        print("-----------------------------------------------------------------------")
        print("promissory_note_list_action")
        print(e)

        return Err(f"Unexpected error: {str(e)}")
