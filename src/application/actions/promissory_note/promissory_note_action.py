from result import Err, Ok
from domain.entities.filter import FilterPromissoryNote
from domain.repositories.promissory_note.promissorynotes_repository import (
    PromissoryNoteRepository,
)
from infrastructure.session_transaction import session_transaction


@session_transaction
def promissory_note_list(data, context):
    try:
        session = context.get("session")
        filter_promissory_note = FilterPromissoryNote(**data)

        promissory_note = PromissoryNoteRepository(session).promissory_note_list(
            filter_promissory_note
        )

        if not promissory_note:
            return Ok([])
        return Ok(promissory_note)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
