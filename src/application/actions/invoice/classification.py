import json
import logging

from result import Err, Ok
from sqlalchemy.exc import IntegrityError
from uuid_extensions import uuid7

from application.actions.credit.credit_notes import create_credit_note
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_documents_type import GeneralDocument
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.filter import FilterBilling
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.invoices import Invoices
from domain.repositories.base_repository import BaseRepository
from domain.repositories.companies.subsidiary import SubsidiariesRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.invoice.invoice_repository import (
    InvoiceBalanceRepository, InvoiceRepository)
from domain.repositories.payments.payments import RelationshipPaymentInvoiceRepository
from domain.utils.constants import CatTipoRelacionSat, ErrorCode, Subjects
from domain.utils.response_message import OkMessage
from domain.utils.status_enums import (Facturas, DocumentTypes, NotasDeCredito,
                                       StatusClient, Taxes, receivableReserva)
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)


@register_action("billing-collect.subsidiaries.list.in")
def subsidiaries_list(data, context):
    try:
        subsidiary_type_id = data.get("subsidiary_type_id")
        with SessionManager() as session_manager:
            repository = SubsidiariesRepository(Subsidiaries, session_manager)
            companies = repository.list_subsidiaries(
                subsidiary_type_id=subsidiary_type_id
            )
            return Ok(companies)

        return Ok(repository.get_invoices_by_filters(filter))
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.invoice-by-subsidiary.search.in")
def invoices_list(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)
            if set(data.get("cat_invoices_types_ids", [])) == {e.value for e in receivableReserva}:
                invoices_status = [
                    Facturas.PENDIENTE_DE_PAGO.value,
                    Facturas.PAGADA_PARCIALMENTE.value,
                    Facturas.PAGADA.value
                    ]
                data["object_status_ids"] = invoices_status
            filter = FilterBilling(**data)

        return Ok(repository.get_invoices_for_classification(filter))

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}",
            stack_info=True,
            exc_info=True,
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)


@register_action("billing-collect.receivable.status.update.in")
def invoices_update_status(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)

            for reserva in receivableReserva:
                if data.get("object_status_id") == reserva.value:
                    data, result = create_cancellation_document(data, context)
                    updateData = GeneralDocument(**data)

                    count = repository.update_invoice_field(
                        updateData, field="receivable_class_id"
                    )
                    result["count"] = count
                    return Ok(result)

            updateData = GeneralDocument(**data)
            result = repository.update_invoice_field(updateData, "receivable_class_id")

        return Ok(result)

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}",
            stack_info=True,
            exc_info=True,
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)


def build_by_invoice(context, invoice_id, comment):
    with SessionManager() as session_manager:
        balance, total = InvoiceBalanceRepository(
            session_manager.session
        ).calc_invoice_balance(invoice_id)

    credit_note = init_json_credit_note()
    credit_note = get_invoice_data(context, invoice_id, credit_note, comment, balance)
    credit_note = get_customer_data(credit_note)
    credit_note = get_usocfdi(credit_note, invoice_id)
    credit_note = get_invoice_details(context, credit_note, invoice_id, balance)
    return credit_note


def build_by_payment(context, document_id, comment):
    with SessionManager() as session_manager:
        total, amount_related = RelationshipPaymentInvoiceRepository(
            session_manager.session
        ).verify_available_payment(document_id)
    
    balance = (total or 0) - (amount_related or 0)
    credit_note = init_json_credit_note()
    credit_note = get_invoice_data(context, document_id, credit_note, comment, balance)
    credit_note = get_customer_data(credit_note)
    # credit_note = get_usocfdi(credit_note, document_id)
    credit_note = get_invoice_details(context, credit_note, document_id, balance)
    return credit_note


def create_cancellation_document(
    data, context, typeDocument=DocumentTypes.FACTURA.value
):
    count = 0
    respuesta = ""
    documents = []
    for document_id in data.get("document_ids", []):
        if typeDocument == DocumentTypes.FACTURA.value:
            credit_note = build_by_invoice(
                context,
                document_id,
                data.get("comment", ""),
            )
        elif typeDocument == DocumentTypes.PAGO.value:
            credit_note = build_by_payment(
                context,
                document_id,
                data.get("comment", ""),
            )

        error = credit_note.get("error", "")
        folio = credit_note.get("folio", "")
        credit_note.pop("error", None)
        credit_note.pop("folio", None)
        logger.info(
            "request_id: %s - response:credit_note: %s",
            context.get("request_id"),
            json.dumps(credit_note, indent=4, default=str),
        )

        if error == "":
            try:
                response = create_credit_note(credit_note, context)
            except Exception as e:
                logger.info(
                    f"request_id: {context.get('request_id')} - "
                    "Error en evento create_credit_note"
                )
                logger.error(e, exc_info=True, stack_info=True)
                return Err(ErrorCode.UNEXPECTED_ERROR.value)
        else:
            error = error[:-2]
            respuesta = f"{respuesta}Folio {folio}: {error} \n"
            response = Err(error)
            logger.info(
                f" request_id: {context.get('request_id')} - "
                "No se creo nota de credito: {error}"
            )

        if isinstance(response, Ok):
            folios = [
                msg.split(": ")[1]
                for msg in response
                if ": " in msg
                and msg.split(": ")[0] == OkMessage.CREDIT_NOTE_SUCCESS.value
            ]

            if len(folios):
                count += len(folios)
                documents.append(document_id)
            else:
                respuesta = f"{respuesta}Folio {folio}: "
                "Problema al crear documento de cancelación \n"
        logger.info(
            f" request_id: {context.get('request_id')} - response: {response}"  # noqa
        )

    data["document_ids"] = documents
    return data, {"count": count, "response": respuesta}


def init_json_credit_note():
    new_json = {}
    new_json.setdefault("credit_note_fixed_data", {})
    new_json.setdefault("credit_note_details", [])
    new_json.setdefault("credit_note_invoices", [])
    new_json.setdefault("credit_note_general_public", None)
    new_json.setdefault("credit_note_cfdi_relationship", None)
    new_json["credit_note_id"] = uuid7()
    new_json["cost_center_description"] = ""
    new_json["error"] = ""
    new_json["credit_note_fixed_data"]["credit_note_fixed_data_id"] = uuid7()
    new_json["credit_note_fixed_data"]["credit_note_id"] = new_json.get(
        "credit_note_id"
    )
    new_json["object_status_id"] = NotasDeCredito.RELACIONADA.value
    new_json["subject_id"] = Subjects.AFECTACION_DE_INGRESOS.value
    new_json["cat_tiporelacion_sat_id"] = (
        CatTipoRelacionSat.NC_DE_DOC_RELACIONADOS_01.value
    )

    return new_json


def get_invoice_data(context, invoice_id, credit_note, comment, balance=0):
    try:
        with SessionManager() as session_manager:
            repository = BaseRepository(model=None, session=session_manager.session)
            invoice_data = repository.get_data_by_id(Invoices, invoice_id)
            if invoice_data:
                credit_note["customer_id"] = invoice_data.customer_id or ""
                credit_note["folio"] = invoice_data.folio or ""
                credit_note["comments"] = (
                    f"{comment if comment else 'FACTURA ENVIADA A RESERVA'} CON FOLIO: {credit_note.get('folio')}"
                )
                credit_note["company_id"] = invoice_data.company_id or ""
                credit_note["subsidiary_id"] = invoice_data.subsidiary_id or ""
                credit_note["cost_center"] = invoice_data.cost_center or ""
                credit_note["subtotal"] = balance
                credit_note["amount_retained"] = invoice_data.amount_retained or 0
                credit_note["type_retained"] = invoice_data.type_retained or ""
                credit_note["iva_amount"] = 0
                credit_note["ieps_amount"] = invoice_data.ieps_amount or 0
                credit_note["iva_amount_withheld"] = (
                    invoice_data.iva_amount_withheld or 0
                )
                credit_note["iva_cat_taxes_id"] = Taxes.SIN_IVA.value
                credit_note["total"] = balance
                credit_note["exchange_rate"] = invoice_data.exchange_rate or ""
                credit_note["moneda_sat_id"] = invoice_data.cat_moneda_sat_id or ""
                credit_note["cat_document_type_id"] = DocumentTypes.DOC_CANCEL.value
                credit_note["cat_serie_id"] = invoice_data.cat_serie_id or ""
                credit_note["cat_formapago_sat_id"] = (
                    invoice_data.cat_formapago_sat_id or None
                )
                credit_note["cat_metodopago_sat_id"] = (
                    invoice_data.cat_metodopago_sat_id or None
                )

                credit_note = set_credit_note_invoices(credit_note, invoice_id)
            else:
                credit_note["error"] = (
                    f"{credit_note['error']}No hay datos de factura, "
                )
    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

    return credit_note


def get_customer_data(credit_note):
    try:
        with SessionManager() as session_manager:
            customer_repository = CustomerRepository(session_manager=session_manager)
            filter_customer = FilterBilling(
                customer_id=credit_note["customer_id"],
                subsidiary_id=credit_note["subsidiary_id"],
            )
            customer_data = customer_repository.search_or_list_customers(
                filter_customer
            )
            customer_data = customer_data[0]
            if customer_data:
                credit_note["credit_note_fixed_data"]["cat_regimenfiscal_sat_id"] = (
                    customer_data.get("cat_regimenfiscal_sat_id", "")
                )
                credit_note["credit_note_fixed_data"]["short_name"] = customer_data.get(
                    "short_name", ""
                )
                credit_note["credit_note_fixed_data"]["customer_name_id"] = (
                    customer_data.get("customer_name_id", "")
                )
                credit_note["credit_note_fixed_data"]["customer_address_id"] = (
                    customer_data.get("customer_address_id", "")
                )
                credit_note["credit_note_fixed_data"]["rfc"] = customer_data.get(
                    "rfc", ""
                )
                credit_note["credit_note_fixed_data"]["name"] = customer_data.get(
                    "name", ""
                )
                credit_note["credit_note_fixed_data"]["state"] = customer_data.get(
                    "state", ""
                )
                credit_note["credit_note_fixed_data"]["street"] = customer_data.get(
                    "street", ""
                )
                credit_note["credit_note_fixed_data"]["neighborhood"] = (
                    customer_data.get("neighborhood", "")
                )
                credit_note["credit_note_fixed_data"]["zip_code"] = customer_data.get(
                    "zip_code", ""
                )
                credit_note["credit_note_fixed_data"]["outdoor_number"] = (
                    customer_data.get("outdoor_number", "")
                )
                credit_note["credit_note_fixed_data"]["indoor_number"] = (
                    customer_data.get("indoor_number", "")
                )
                credit_note["credit_note_fixed_data"]["country"] = customer_data.get(
                    "country", ""
                )
                credit_note["credit_note_fixed_data"]["cie_sap"] = customer_data.get(
                    "cie_sap", ""
                )
                credit_note["credit_note_fixed_data"]["locality"] = customer_data.get(
                    "locality", ""
                )
                credit_note["credit_note_fixed_data"]["borough"] = customer_data.get(
                    "borough", ""
                )
                credit_note["credit_note_fixed_data"]["domicilio"] = ""
                credit_note["credit_note_fixed_data"] = popEmpty(
                    credit_note.get("credit_note_fixed_data", {})
                )
                credit_note["error"] = (
                    f"{credit_note.get('error', '')}{validateFixedData(credit_note.get('credit_note_fixed_data', {}))}"
                )
            else:
                credit_note["error"] = (
                    f"{credit_note['error']}No hay datos de cliente, "
                )
    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

    return credit_note

def get_usocfdi(credit_note, invoice_id):
    try:
        with SessionManager() as session_manager:
            invoice_repository = InvoiceRepository(Invoices, session_manager)
            fixed_data = invoice_repository.get_data_by_invoice_id(
                InvoiceFixData, invoice_id
            )
            if fixed_data:
                fixed_data = next(iter(fixed_data), None)
                credit_note["credit_note_fixed_data"]["cat_usocfdi_sat_id"] = str(
                    fixed_data.cat_usocfdi_sat_id
                )
                credit_note["credit_note_fixed_data"]["usocfdi_sat"] = str(
                    fixed_data.usocfdi_sat
                )
            else:
                credit_note["error"] = (
                    f"{credit_note['error']}No hay UsoCFDI de cliente, "
                )
    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

    return credit_note
        
def set_credit_note_invoices(credit_note, invoice_id):
    new_cdi = {}
    new_cdi["credit_note_invoice_id"] = uuid7()
    new_cdi["invoice_id"] = invoice_id
    new_cdi["credit_note_id"] = credit_note.get("credit_note_id", "")
    new_cdi["subtotal_related"] = credit_note.get("subtotal", "")
    new_cdi["tax_related"] = 0
    new_cdi["total_related"] = credit_note.get("subtotal", "")
    new_cdi = popEmpty(new_cdi)
    credit_note["credit_note_invoices"] = []
    credit_note["credit_note_invoices"].append(new_cdi)

    return credit_note


def get_invoice_details(context, credit_note, invoice_id, balance=0):
    try:
        with SessionManager() as session_manager:
            invoice_repository = InvoiceRepository(Invoices, session_manager)
            detail_data = invoice_repository.get_data_by_invoice_id(
                InvoiceDetails, invoice_id
            )
            if detail_data:
                if detail_data[0]:
                    detail = detail_data[0]
                    new_detail = {}
                    new_detail["credit_note_detail_id"] = uuid7()
                    new_detail["credit_note_id"] = credit_note.get("credit_note_id")
                    new_detail["quantity"] = "1"
                    new_detail["unit_price"] = balance
                    new_detail["subtotal"] = balance
                    new_detail["discount"] = 0
                    new_detail["iva_amount"] = "0"
                    new_detail["ieps_amount"] = 0
                    new_detail["iva_amount_withheld"] = 0
                    new_detail["ieps_cat_taxes_id"] = None
                    new_detail["withheld_iva_cat_taxes_id"] = None
                    new_detail["total"] = balance
                    new_detail["description"] = detail.description or ""
                    new_detail["cat_claveunidad_sat_id"] = (
                        detail.cat_claveunidad_sat_id or ""
                    )
                    new_detail["cat_producto_servicio_id"] = (
                        detail.cat_producto_servicio_id or ""
                    )
                    credit_note["error"] = (
                        f"{credit_note.get('error', '')}{validateDetail(new_detail)}"
                    )
                    credit_note["credit_note_details"].append(new_detail)
            else:
                credit_note["error"] = (
                    f"{credit_note['error']}No hay datos de concepto de factura, "
                )
    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

    return credit_note


def popEmpty(row):
    for k in row.keys():
        if not (is_valid_variable(row[k])):
            row[k] = ""

    return row


def is_valid_variable(value):
    if value is None:
        return False
    if isinstance(value, (str, list, dict)):
        if isinstance(value, str):
            return value.strip().lower() not in ("", "none", "null")
        return len(value) > 0
    return True


def validateFixedData(row):
    columns = {
        "cat_regimenfiscal_sat_id": "Regimen fiscal",
        "rfc": "RFC",
        "zip_code": "Codigo postal",
    }

    return searchColumsInJson(row, columns)


def validateDetail(row):
    columns = {
        "unit_price": "Precio unitario",
        "quantity": "Cantidad",
        "subtotal": "Subtotal",
        "iva_amount": "Monto de IVA",
        "total": "Total",
    }

    return searchColumsInJson(row, columns)


def searchColumsInJson(row, columns):
    val = ""
    for key, column in columns.items():
        if not row.get(key):
            val += f" {column}, "

    return val
