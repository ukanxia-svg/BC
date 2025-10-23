import json
import logging

from result import Err, Ok
from sqlalchemy.exc import IntegrityError
from uuid_extensions import uuid7
import pendulum
from domain.utils.constants import TZ
from decimal import Decimal, ROUND_DOWN
from application.actions.credit.credit_notes import create_credit_note
from application.actions.custom_action import register_action
from application.events_manager import DOMAIN_EVENTS
from domain.entities.catalogs.cat_documents_type import GeneralDocument
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.filter import FilterBilling
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.invoices import Invoices
from domain.repositories.base_repository import BaseRepository
from domain.repositories.companies.subsidiary import SubsidiariesRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from domain.repositories.invoice.classification_repository import ClassificationRepository
from domain.repositories.payments.payments import RelationshipPaymentInvoiceRepository
from domain.utils.constants import CatTipoRelacionSat, ErrorCode, Subjects, Events
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.response_message import OkMessage
from domain.utils.status_enums import (Facturas, DocumentTypes, NotasDeCredito,
                                       StatusClient, receivableReserva,
                                       debtBackReserva)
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
            repository = ClassificationRepository(Invoices, session_manager)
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


@register_action("billing-collect.receivable-status.update.in")
def invoices_update_status(data, context):
    try:
        with SessionManager() as session_manager:
            repository = ClassificationRepository(Invoices, session_manager)
            status = data.get("object_status_id")

            event = Events.DEBT_RESERVE.value if status in (r.value for r in receivableReserva) else None
            result = change_recievable_class(context, repository, data, session_manager, event)

        return Ok(result)

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}",
            stack_info=True,
            exc_info=True,
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

@register_action("billing-collect.cancellation-document.create.in")
def cancellation_document_reserve(data, context):
    try:
        with SessionManager() as session_manager:
            data, result, doc_cancel = create_cancellation_document(data, context, session_manager)
                    
            if data.get("document_ids") and doc_cancel:
                data_out = {
                    "document_ids": [doc_cancel],
                    "cat_document_type_id": DocumentTypes.FACTURA.value
                }
                DOMAIN_EVENTS[context["event"]][0]["data"] = deep_type_to_string(
                    data_out
                )

        return Ok(result)

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}",
            stack_info=True,
            exc_info=True,
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

def change_recievable_class(context, repository, data, session_manager, event=""):
    document_id = data.get("document_ids")[0]

    old_receivable = get_old_receivable_class(session_manager, document_id)
    old_receivable = str(old_receivable)

    updateData = GeneralDocument(**data)
    result = repository.update_invoice_field(
        updateData, field="receivable_class_id", email=context.get("email")
    )

    event = event or set_event_out(old_receivable)

    if event == Events.DEBT_BACK.value:
        repository.delete_doc_cancellation(document_id)

    data_out = {
        "invoice": [{"invoice_id": document_id, "object_status_id": old_receivable}]
    }

    DOMAIN_EVENTS[context["event"]] = [{"event": event, "data": data_out}]

    return result

def get_old_receivable_class(session_manager, invoice_id):
    repository = BaseRepository(model=None, session=session_manager.session)
    invoice_data = repository.get_data_by_id(Invoices, invoice_id)
    return getattr(invoice_data, "receivable_class_id", None) if invoice_data else None

def set_event_out(status):
    return (
        Events.DEBT_INVOICE.value
        if status in (debtBackReserva.COBRABLE.value)
        else Events.DEBT_BACK.value
    )

def build_by_invoice(invoice_id, data, session_manager):
    comment = data.get("comment", "")
    receivable = data.get("object_status_id", None)

    credit_note = init_json_credit_note()
    credit_note = get_invoice_data(invoice_id, credit_note, comment, session_manager, receivable)
    credit_note = get_customer_data(credit_note, session_manager)
    credit_note = get_usocfdi(credit_note, invoice_id, session_manager)
    credit_note = get_invoice_details(credit_note, invoice_id, session_manager)
    credit_note["error"] = (
        f"{credit_note.get('error', '')}{validateCreditData(credit_note)}"
    )
    credit_note["receivable_class_id"] = receivable
    return credit_note


def build_by_payment(context, document_id, comment, session_manager):
    total, amount_related = RelationshipPaymentInvoiceRepository(
        session_manager.session
    ).verify_available_payment(document_id)
    
    balance = (total or 0) - (amount_related or 0)
    credit_note = init_json_credit_note()
    credit_note = get_invoice_data(document_id, credit_note, comment, balance, session_manager)
    credit_note = get_customer_data(credit_note, session_manager)
    credit_note = get_invoice_details(credit_note, document_id, balance, session_manager)
    return credit_note


def create_cancellation_document(
    data, context, session_manager, typeDocument=DocumentTypes.FACTURA.value,
):
    count = 0
    respuesta = ""
    documents = []

    document_id = next(iter(data.get("document_ids", [])), None)

    if typeDocument == DocumentTypes.FACTURA.value:
        credit_note = build_by_invoice(
            document_id,
            data,
            session_manager
        )
    elif typeDocument == DocumentTypes.PAGO.value:
        credit_note = build_by_payment(
            document_id,
            data.get("comment", ""),
            session_manager
        )

    doc_id = credit_note.get("credit_note_id", None)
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
            return Err(ErrorCode.ERROR_IN_DOCUMENT.value)
    else:
        error = error[:-2]
        respuesta = f"{respuesta}Folio {folio}: {error} \n"
        response = Err(error)
        logger.info(
            f" request_id: {context.get('request_id')} - "
            f"No se creo nota de credito: {error}"
        )
    if isinstance(response, Err):
        return credit_note_not_created(data, respuesta)

    folios = [
        msg.split(": ")[1]
        for msg in response
        if ": " in msg
        and msg.split(": ")[0] == OkMessage.CREDIT_NOTE_SUCCESS.value
    ]

    if len(folios) < 1:
        return credit_note_not_created(data, respuesta)

    count += len(folios)
    documents.append(document_id)

    logger.info(
        f" request_id: {context.get('request_id')} - response: {response}"  # noqa
    )

    data["document_ids"] = documents
    return data, {"count": count, "response": respuesta}, doc_id

def credit_note_not_created(data, respuesta):
    respuesta = f"{respuesta}"
    "Problema al crear documento de cancelación \n"
    data["document_ids"] = []
    return data, {"count": 0, "response": respuesta}, None

def init_json_credit_note():
    new_json = {}
    new_json.setdefault("credit_note_fixed_data", {})
    new_json.setdefault("credit_note_details", [])
    new_json.setdefault("credit_note_invoices", [])
    new_json.setdefault("credit_note_general_public", None)
    new_json.setdefault("credit_note_cfdi_relationship", None)
    new_json["credit_note_id"] = str(uuid7())
    new_json["cost_center_description"] = ""
    new_json["error"] = ""
    new_json["credit_note_fixed_data"]["credit_note_fixed_data_id"] = uuid7()
    new_json["credit_note_fixed_data"]["credit_note_id"] = new_json.get(
        "credit_note_id"
    )
    new_json["object_status_id"] = NotasDeCredito.RELACIONADA.value
    new_json["subject_id"] = Subjects.CANCELACION_DE_DOCUMENTOS.value
    new_json["date_maturity"] = pendulum.now(TZ)
    new_json["is_electronic"] = False
    new_json["cat_tiporelacion_sat_id"] = (
        CatTipoRelacionSat.NC_DE_DOC_RELACIONADOS_01.value
    )

    return new_json


def get_invoice_data(invoice_id, credit_note, comment, session_manager=None, receivable=""):
    try:
        repository = BaseRepository(model=None, session=session_manager.session)
        invoice_data = repository.get_data_by_id(Invoices, invoice_id)
        if invoice_data:
            balance = invoice_data.balance or 0
            iva_cat_tax_id = getattr(invoice_data, "iva_cat_taxes_id", None)
            iva_number = 0.0
            if iva_cat_tax_id:
                tax_data = repository.get_data_by_id(CatTaxes, iva_cat_tax_id)
                iva_number = Decimal(str(getattr(tax_data, "tax_number", 0.0))).quantize(
                    Decimal("0.00"), rounding=ROUND_DOWN
                )
            iva_amount = balance * iva_number
            credit_note["customer_id"] = invoice_data.customer_id or ""
            credit_note["folio"] = int(invoice_data.folio) if invoice_data.folio not in (None, "") else ""
            credit_note["comments"] = (
                f"{comment if comment else 'CANCELACION DE LA FACTURA'} {credit_note.get('folio')}"
            )
            credit_note["company_id"] = invoice_data.company_id or ""
            credit_note["subsidiary_id"] = invoice_data.subsidiary_id or ""
            credit_note["cost_center"] = ""
            credit_note["subtotal"] = balance - iva_amount
            credit_note["amount_retained"] = 0
            credit_note["type_retained"] = ""
            credit_note["iva_amount"] = iva_amount
            credit_note["ieps_amount"] = 0
            credit_note["iva_amount_withheld"] = 0
            credit_note["iva_cat_taxes_id"] = iva_cat_tax_id
            credit_note["total"] = balance
            credit_note["exchange_rate"] = "1"
            credit_note["moneda_sat_id"] = invoice_data.cat_moneda_sat_id or ""
            credit_note["cat_document_type_id"] = DocumentTypes.DOC_CANCEL.value
            credit_note["cat_serie_id"] = invoice_data.cat_serie_id or ""
            credit_note["cat_formapago_sat_id"] = None
            credit_note["cat_metodopago_sat_id"] = (
                invoice_data.cat_metodopago_sat_id or None
            )
            credit_note = set_credit_note_invoices(credit_note, invoice_id, receivable)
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


def get_customer_data(credit_note, session_manager):
    try:
        customer_repository = CustomerRepository(session_manager=session_manager)
        filter_customer = FilterBilling(
            customer_id=credit_note["customer_id"],
            subsidiary_id=credit_note["subsidiary_id"],
            object_status_ids=[StatusClient.ACTIVO.value]
        )
        customer_data = customer_repository.search_or_list_customers(
            filters=filter_customer
        )
        if customer_data:
            customer_data = customer_data[0]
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
            credit_note["credit_note_fixed_data"]["cie_sap"] = str(customer_data.get(
                "cie_sap", 0
            ))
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

def get_usocfdi(credit_note, invoice_id, session_manager):
    try:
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
        
def set_credit_note_invoices(credit_note, invoice_id, receivable=None):
    new_cdi = {}
    new_cdi["credit_note_invoice_id"] = uuid7()
    new_cdi["invoice_id"] = invoice_id
    new_cdi["document_id"] = invoice_id
    new_cdi["credit_note_id"] = credit_note.get("credit_note_id", "")
    new_cdi["subtotal_related"] = credit_note.get("subtotal", "")
    new_cdi["tax_related"] = credit_note.get("iva_amount", "")
    new_cdi["total_related"] = credit_note.get("total", "")
    new_cdi["cat_document_type_id"] = DocumentTypes.FACTURA.value
    new_cdi["press_bell_amount_gt"] = 0
    new_cdi["application_date"] = pendulum.now(TZ)
    new_cdi["receivable_class_id"] = receivable
    new_cdi["exchange_rate"] = 1
    new_cdi = popEmpty(new_cdi)
    credit_note["credit_note_invoices"] = []
    credit_note["credit_note_invoices"].append(new_cdi)

    return credit_note


def get_invoice_details(credit_note, invoice_id, session_manager=None):
    try:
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
                new_detail["unit_price"] = credit_note.get("subtotal")
                new_detail["subtotal"] = credit_note.get("subtotal")
                new_detail["discount"] = 0
                new_detail["iva_amount"] = credit_note.get("iva_amount")
                new_detail["ieps_amount"] = 0
                new_detail["iva_amount_withheld"] = 0
                new_detail["ieps_cat_taxes_id"] = None
                new_detail["withheld_iva_cat_taxes_id"] = None
                new_detail["total"] = credit_note.get("total")
                new_detail["description"] = ""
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


def validateCreditData(row):
    columns = {
        "subsidiary_id": "Sucursal",
        "company_id": "Compañia"
    }

    return searchColumsInJson(row, columns)


def validateDetail(row):
    columns = {
        "quantity": "Cantidad",
        "total": "Total",
    }

    return searchColumsInJson(row, columns)


def searchColumsInJson(row, columns):
    val = ""
    for key, column in columns.items():
        if not row.get(key):
            val += f" {column}, "

    return val
