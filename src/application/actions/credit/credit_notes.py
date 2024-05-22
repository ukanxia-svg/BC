import logging
from result import Ok, Err
from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.invoice.invoices import Invoices
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from domain.utils.data_sanitization_utils import sanatize_data
from domain.utils.replace_to_str import replace_to_str
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.entities.filter import FilterCreditNotes, FilterBilling
from domain.utils.constants import ActionTypes, ErrorCode

from domain.entities.credit.credit import (
    CfdisRelationship,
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
        if not value:
            return False

    return True


@register_action("billing-collect.credit-note.create.in")
def create_credit_note(data, context):
    try:
        with SessionManager() as session_manager:
            import_retained = data.get("import_retained")
            retained_discount = 0

            subtotals = 0
            if import_retained:
                    amount_retained = float(import_retained.get("amount_retained", 0))
                    type_retained = import_retained.get("type_retained", "fixed")
                    retained_discount = import_retained_calculations(amount_retained, type_retained, subtotals)
                    subtotals -= retained_discount
            tax_amounts = 0
            totals = 0
            ieps_amount = 0

            if data.get("credit_note_details"):
                for detail in data.get("credit_note_details"):
                    if validate_not_null_values(
                        [
                            detail.get("unit_price"),
                            detail.get("quantity"),
                            detail.get("subtotal"),
                            detail.get("tax_rate"),
                            detail.get("tax_amount"),
                            detail.get("ieps_amount"),
                        ]
                    ):
                        detail["subtotal"] = detail.get("unit_price") * detail.get(
                            "quantity"
                        )
                        subtotals += detail["subtotal"]
                        detail["tax_amount"] = detail.get("subtotal") * data.get(
                            "tax_rate"
                        )
                        tax_amounts += detail["tax_amount"]
                        ieps_amount += detail["ieps_amount"]
                        detail["total"] = detail.get("subtotal") + detail.get(
                            "tax_amount"
                        )
                        totals += detail["total"]

                        data["subtotal"] = subtotals
                        data["tax_amount"] = tax_amounts
                        data["ieps_amount"] = ieps_amount
                        data["total"] = totals

                    credit_note_detail_repository = CreditNoteDetailRepository(
                        session_manager
                    )
                    credit_note_detail_repository.credit_note_detail_add(
                        CreditNoteDetail(**detail)
                    )

            if data.get("credit_note_invoices"):
                for invoice in data.get("credit_note_invoices"):
                    credit_note_invoice_repository = CreditNoteInvoiceRepository(
                        session_manager
                    )
                    credit_note_invoice_repository.add_credit_note_invoince(
                        CreditNoteInvoice(**invoice)
                    )

            if data.get("credit_note_general_public"):
                invoice_repository = InvoiceRepository(Invoices, session_manager)
                invoice_repository.insert(
                    GeneralPublic(**data.get("credit_note_general_public"))
                )
            if data.get("credit_note_fixed_data"):
                credit_note_fixed_data_repository = CreditNoteFixedDataRepository(
                    session_manager
                )
                credit_note_fixed_data_repository.credit_note_fixed_data_add(
                    CreditNoteFixedData(**data.get("credit_note_fixed_data"))
                )

            credit_note_repository = CreditNoteRepository(session_manager)
            credit_note_repository.credit_note_add(CreditNote(**data))

            if data.get("credit_note_cfdi_relationship"):
                for cfdi_data in data.get("credit_note_cfdi_relationship"):
                    credit_note_repository.add_relationship(
                        CfdisRelationship(**cfdi_data)
                    )

            return Ok(ActionTypes.CREDIT_NOTES_SEARCH.value)
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)

def import_retained_calculations(amount_retained, type_retained, subtotal):
    if type_retained == "Millar":
        percentage_value = amount_retained / 100
        return 1000 * percentage_value
    elif type_retained == "Porcentaje":
        return (amount_retained / 100) * subtotal
    return 0

@register_action("billing-collect.filter-credit-note.in")
def search_credit_note(data, context):
    try:
        with SessionManager() as session_manager:
            credit_note_repository = CreditNoteRepository(session_manager)
            match (data.get("action_type")):
                case ActionTypes.CREDIT_NOTES_SEARCH.value:
                    filter = FilterCreditNotes(**data["filter_credit_notes"])
                    results = credit_note_repository.credit_note_search(
                        filter, (len(data) > 0 or data != None)
                    )

                case ActionTypes.CFDI_RELATIONSHIP_SEARCH.value:
                    filter = FilterBilling(**data["filter_billing"])
                    results = credit_note_repository.credit_note_cfdi_search(
                        filter, (len(data) > 0 or data != None)
                    )

                case _:
                    return Err(ErrorCode.CASE_NOT_VALID.value)

            if results == None or len(results) == 0:
                return Ok("No results")

            formatted_results = [
                replace_to_str(
                    {column: getattr(result, column) for column in result._fields}
                )
                for result in results
            ]

            return Ok(formatted_results)
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)


@register_action("billing-collect.credit-note-invoice.list.in")
def invoices_list(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)
            results = repository.get_invoices_for_credit_notes(FilterBilling(**data))
            if not results:
                return Ok([])
            return Ok(sanatize_data(results))
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.type-relationship-by-document.get")
def get_tipo_relacion_by_document_type(data, context):
    cat_document_type_id = data.get("cat_document_type_id")
    if not cat_document_type_id:
        return Err("cat_document_type_id is required")

    with SessionManager() as session_manager:
        tipo_relacion_repository = CreditNoteRepository(session_manager)
        formatted_result = tipo_relacion_repository.get_tipo_relacion_by_document_type(
            cat_document_type_id
        )

        if formatted_result:
            return Ok(formatted_result)
