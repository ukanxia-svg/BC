from result import Ok, Err
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.entities.filter import FilterCreditNotes

from domain.entities.credit.credit import (
    CreditNote,
    CreditNoteFixedData,
    CreditNoteDetail,
    CreditNoteInvoice,
)
from domain.repositories.credit.credit import (
    CreditNoteRepository,
    CreditNoteDetailRepository,
    CreditNoteFixedDataRepository,
    CreditNoteInvoiceRepository,
)


@register_action("billing-collect-credit-note-create-in")
def create_credit_note(data, context):
    with SessionManager() as session_manager:
        subtotals = 0
        tax_amounts = 0
        totals = 0

        credit_note_detail_repository = CreditNoteDetailRepository(session_manager)
        for detail in data.get("credit_note_details"):
            detail["subtotal"] = detail.get("unit_price") * detail.get("quantity")
            subtotals += detail["subtotal"]
            detail["tax_amount"] = detail.get("subtotal") * data.get("tax_rate")
            tax_amounts += detail["tax_amount"]
            detail["total"] = detail.get("subtotal") + detail.get("tax_amount")
            totals += detail["total"]

            credit_note_detail_repository.credit_note_detail_add(
                CreditNoteDetail(**detail)
            )

        credit_note_invoice_repository = CreditNoteInvoiceRepository(session_manager)
        for invoice in data.get("credit_note_invoices"):
            credit_note_invoice_repository.add_credit_note_invoince(
                CreditNoteInvoice(**invoice)
            )

        data["subtotal"] = subtotals
        data["tax_amount"] = tax_amounts
        data["total"] = totals

        credit_note = CreditNote(**data)
        credit_note_repository = CreditNoteRepository(session_manager)
        credit_note_repository.credit_note_add(credit_note)

        credit_note_fixed_data_repository = CreditNoteFixedDataRepository(
            session_manager
        )
        credit_note_fixed_data_repository.credit_note_fixed_data_add(
            CreditNoteFixedData(**data.get("credit_note_fixed_data"))
        )

    return Ok("Credit note created successfully")


@register_action("billing-collect-credit-note-filter-in")
def search_credit_note(data, context):
    filter = FilterCreditNotes(**data)

    with SessionManager() as session_manager:
        credit_note_repository = CreditNoteRepository(session_manager)
        results = credit_note_repository.credit_note_search(filter)

        if results == None or len(results) == 0:
            return []
        else:
            credit_notes = [item.model_dump() for item in results]

        return credit_notes
