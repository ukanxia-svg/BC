import logging
from result import Ok, Err
from sqlalchemy import alias, case, func
from sqlmodel import select
from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.invoice.invoices import Invoices
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from domain.utils.data_sanitization_utils import sanatize_data
from domain.utils.replace_to_str import replace_to_str
from domain.utils.status_enums import Facturas, NotasDeCredito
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
from domain.repositories.cfdis.cfdis import CFDIRepository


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
            usuario = context["email"]
            subtotals = 0
            tax_amounts = 0
            totals = 0
            ieps_amount = 0

            credit_note_repository = CreditNoteRepository(session_manager)
            credit_note = CreditNote(**data)
            credit_note.created_by = usuario
            credit_note.updated_by = usuario
            credit_note_repository.credit_note_add(credit_note)

            if data.get("credit_note_details"):
                for detail in data.get("credit_note_details"):
                    if validate_not_null_values(
                        [
                            detail.get("unit_price"),
                            detail.get("quantity"),
                            detail.get("subtotal"),
                            detail.get("tax_rate"),
                            detail.get("iva_amount"),
                            detail.get("ieps_amount"),
                        ]
                    ):
                        detail["subtotal"] = detail.get("unit_price") * detail.get(
                            "quantity"
                        )
                        subtotals += detail["subtotal"]
                        detail["iva_amount"] = detail.get("subtotal") * data.get(
                            "tax_rate"
                        )
                        tax_amounts += detail["iva_amount"]
                        ieps_amount += detail["ieps_amount"]
                        detail["total"] = detail.get("subtotal") + detail.get(
                            "iva_amount"
                        )
                        totals += detail["total"]

                        data["subtotal"] = subtotals
                        data["iva_amount"] = tax_amounts
                        data["ieps_amount"] = ieps_amount
                        data["total"] = totals

                    credit_note_detail_repository = CreditNoteDetailRepository(
                        session_manager
                    )
                    credit_note_detail = CreditNoteDetail(**detail)
                    credit_note_detail.created_by = usuario
                    credit_note_detail.updated_by = usuario
                    credit_note_detail_repository.credit_note_detail_add(
                        credit_note_detail
                    )

            if data.get("credit_note_invoices"):
                for invoice in data.get("credit_note_invoices"):
                    credit_note_invoice_repository = CreditNoteInvoiceRepository(
                        session_manager
                    )
                    credit_note_invoice_repository.created_by = usuario
                    credit_note_invoice_repository.updated_by = usuario
                    credit_note_invoice_repository.add_credit_note_invoince(
                        CreditNoteInvoice(**invoice)
                    )

                    stmt_balance = (
                        select(
                            CreditNoteInvoice.invoice_id,
                            func.coalesce(
                                func.sum(CreditNoteInvoice.subtotal_related), 0
                            ).label("balance"),
                        )
                        .group_by(CreditNoteInvoice.invoice_id)
                        .subquery()
                    )

                    Balance = alias(stmt_balance)

                    calculate_balance = func.coalesce(
                        case(
                            (Balance.c.balance == None, Invoices.total),
                            (Balance.c.balance < 0, 0),
                            (
                                Balance.c.balance >= 0,
                                func.greatest(Invoices.total - Balance.c.balance, 0),
                            ),
                        ),
                        Invoices.total,
                    ).label("balance")

                    invoice_query = (
                        select(Invoices.invoice_id, Invoices.total, calculate_balance)
                        .select_from(Invoices)
                        .join(Balance, Invoices.invoice_id == Balance.c.invoice_id)
                        .where(Invoices.invoice_id == invoice["invoice_id"])
                    )

                    selected_invoice_result = session_manager.session.exec(
                        invoice_query
                    ).all()

                    selected_invoice_data = selected_invoice_result[0]

                    selected_invoice = session_manager.session.get(
                        Invoices, selected_invoice_data.invoice_id
                    )

                    if selected_invoice_data.balance is None:
                        selected_invoice.object_status_id = (
                            Facturas.PENDIENTE_DE_PAGO.value
                        )
                    else:
                        if selected_invoice_data.balance <= 0:
                            selected_invoice.object_status_id = Facturas.PAGADA.value
                        elif (
                            selected_invoice_data.balance < selected_invoice_data.total
                        ):
                            selected_invoice.object_status_id = (
                                Facturas.PAGADA_PARCIALMENTE.value
                            )

                    session_manager.session.add(selected_invoice)

            if data.get("credit_note_general_public"):
                general_public_repository = GeneralPublic(session_manager)
                credit_note_general_public = GeneralPublic(
                    **data.get("credit_note_general_public")
                )
                credit_note_general_public.created_by = usuario
                credit_note_general_public.updated_by = usuario
                credit_note_general_public.document_id = data.credit_note_id
                credit_note_general_public.cat_document_type_id = (
                    data.cat_document_type_id
                )
                general_public_repository.session.add(credit_note_general_public)

            if data.get("credit_note_fixed_data"):
                credit_note_fixed_data_repository = CreditNoteFixedDataRepository(
                    session_manager
                )
                credit_note_fixed_data = CreditNoteFixedData(
                    **data.get("credit_note_fixed_data")
                )
                credit_note_fixed_data.created_by = usuario
                credit_note_fixed_data.updated_by = usuario
                credit_note_fixed_data_repository.credit_note_fixed_data_add(
                    credit_note_fixed_data
                )

            repository_cfdi_relationship = CFDIRepository(session_manager)
            if data.get("credit_note_cfdi_relationship"):
                for cfdi_data in data.get("credit_note_cfdi_relationship"):
                    cfdi_relationship = CfdisRelationship(**cfdi_data)
                    cfdi_relationship.created_by = usuario
                    repository_cfdi_relationship.cfdi_add_relationship(
                        cfdi_relationship
                    )

                credit_note_query = select(CreditNote).where(
                    CreditNote.credit_note_id == data.get("credit_note_id")
                )
                credit_note = session_manager.session.exec(credit_note_query).one()
                credit_note.object_status_id = NotasDeCredito.ENV_CANCELACION.value
                session_manager.session.add(credit_note)

            return Ok(ActionTypes.CREDIT_NOTES_SEARCH.value)
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)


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
