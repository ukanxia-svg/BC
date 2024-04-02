import logging
from result import Ok, Err
from domain.utils.replace_to_str import replace_to_str
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.entities.filter import FilterCreditNotes
from domain.utils.constants import ErrorCode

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


logger = logging.getLogger(__name__)

def validate_not_null_values(values):
    for value in values:
        if(value == None):
            return False

    return True

@register_action("billing-collect-credit-note-create-in")
def create_credit_note(data, context):
    try:
        with SessionManager() as session_manager:
            subtotals = 0
            tax_amounts = 0
            totals = 0

            credit_note_detail_repository = CreditNoteDetailRepository(session_manager)
            credit_note_invoice_repository = CreditNoteInvoiceRepository(session_manager)

            if(len(data.get("credit_note_details")) > 0):
                for detail in data.get("credit_note_details"):
                    if validate_not_null_values([
                        detail.get("unit_price"),
                        detail.get("quantity"),
                        detail.get("subtotal"),
                        detail.get("tax_rate"),
                        detail.get("tax_amount")
                        ]):
                            detail["subtotal"] = detail.get("unit_price") * detail.get("quantity")
                            subtotals += detail["subtotal"]
                            detail["tax_amount"] = detail.get("subtotal") * data.get("tax_rate")
                            tax_amounts += detail["tax_amount"]
                            detail["total"] = detail.get("subtotal") + detail.get("tax_amount")
                            totals += detail["total"]

                            credit_note_detail_repository.credit_note_detail_add(
                                CreditNoteDetail(**detail)
                            )

                            data["subtotal"] = subtotals
                            data["tax_amount"] = tax_amounts
                            data["total"] = totals

            if(len(data.get("credit_note_invoices")) > 0):
                for invoice in data.get("credit_note_invoices"):
                    credit_note_invoice_repository.add_credit_note_invoince(
                        CreditNoteInvoice(**invoice)
                    )

            credit_note = CreditNote(**data)
            credit_note_repository = CreditNoteRepository(session_manager)
            credit_note_repository.credit_note_add(credit_note)

            credit_note_fixed_data_repository = CreditNoteFixedDataRepository(session_manager)
            credit_note_fixed_data_repository.credit_note_fixed_data_add(
                CreditNoteFixedData(**data.get("credit_note_fixed_data"))
            )

            return Ok("Credit note created successfully")
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)

@register_action("billing-collect-filter-credit-note-in")
def search_credit_note(data, context):
    try:
        filter = FilterCreditNotes(**data)

        with SessionManager() as session_manager:
            credit_note_repository = CreditNoteRepository(session_manager)
            results = credit_note_repository.credit_note_search(filter, (len(data) > 0 or data != None))

            if results == None or len(results) == 0:
                return Ok("No results")
            
            credit_notes = []
            for result in results:
                credit_note_dict = {attr: getattr(result.get('CreditNote'), attr) for attr in result.get('CreditNote').__dict__ if not attr.startswith('_')}
                credit_notes.append(replace_to_str(credit_note_dict))

            return Ok(credit_notes)
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)
