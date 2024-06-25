from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.filter import FilterPromissoryNote
from domain.entities.promissory_note.invoice_promissory_note import InvoicePromissoryNote
from domain.repositories.promissory_note.promissorynotes_repository import (
    PromissoryNoteRepository,
)
from domain.utils.constants import TZ
from datetime import datetime
from infrastructure.session_manager import SessionManager
import pendulum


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
            ).promissory_note_invoice(filter_promissory_note)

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
    

@register_action("billing-collect.invoice-promissory-note.create.in")
def invoice_promissory_note_add(data, context):
    try:
        with SessionManager() as session_manager:
            usuario = context["email"]
            invoice_promissory_note = InvoicePromissoryNote(**data)
            date_str = data['invoice_promissory_note_date'].replace("'", "")
            invoice_promissory_note.invoice_promissory_note_date = datetime.strptime(date_str, "%d-%m%Y")

            invoice_promissory_note.invoice_promissory_note_user = usuario
            invoice_promissory_note.updated_by = usuario
            invoice_promissory_note.created_by = usuario
            invoice_promissory_note.updated_at = pendulum.now(tz=TZ)
            invoice_promissory_note.created_at = pendulum.now(tz=TZ)

            

            promissory_note_repository = PromissoryNoteRepository(
                session_manager
                ).promissory_note_add(invoice_promissory_note)
            
            if not promissory_note_repository:
                return Ok([])
            return Ok(promissory_note_repository)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")