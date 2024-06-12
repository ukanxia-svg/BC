from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.filter import FilterPromissoryNote
from domain.repositories.promissory_note.promissorynotes_repository import (
    PromissoryNoteRepository,
)
from infrastructure.session_manager import SessionManager


@register_action("billing-collect.promissory-notes.search.in")
def promissory_note_list(data, context):
    try:

        with SessionManager() as session_manager:
            filter_promissory_note = FilterPromissoryNote(**data)

            promissory_note = PromissoryNoteRepository(
                session_manager
            ).promissory_note_list(filter_promissory_note)


            if not promissory_note:
                return Ok([])
            result = [
                
            ]
            return Ok(promissory_note)

    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.promissory-notes-invoice.search.in")
def promissory_note_invoice(data, context):
    try:

        with SessionManager() as session_manager:
            filter_promissory_note = FilterPromissoryNote(**data)

            promissory_note = PromissoryNoteRepository(
                session_manager
            ).promissory_note_related(filter_promissory_note)

            if not promissory_note:
                return Ok([])
            return Ok(promissory_note)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.promissory-notes-related.search.in")
def promissory_note_related(data, context):
    try:

        with SessionManager() as session_manager:
            filter_promissory_note = FilterPromissoryNote(**data)

            promissory_note = PromissoryNoteRepository(
                session_manager
            ).promissory_note_related(filter_promissory_note)

            if not promissory_note:
                return Ok([])
            return Ok(promissory_note)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
