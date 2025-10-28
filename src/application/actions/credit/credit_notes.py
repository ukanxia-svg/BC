import logging
from result import Ok, Err
from uuid_extensions import uuid7
from domain.entities.other_income.other_incomes_details import OtherIncomeDetail
from domain.entities.other_income.other_income_invoices import OtherIncomeInvoice
from domain.repositories.Contract.contract import ContractRepository
from sqlmodel import select
from decimal import ROUND_HALF_UP, Decimal
from application.events_manager import DOMAIN_EVENTS, DomainEvents
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_meses_sat import CatMesesSat
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_periodicidad_sat import CatPeriodicidadSat
from domain.entities.catalogs.cat_productos_servicios_sat import (
    CatProductosServiciosSat,
)
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_tiporelacion_sat import CatTiporelacionSat
from domain.entities.companies.company import Company
from domain.entities.companies.subsidiary import Subsidiaries as SubsidiariesModel
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.flat_fee import FlatFeeInvoices, FlatFees
from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.invoice.invoices import Invoices
from domain.entities.multi_pac.xml_set_credit_notes import (
    BodyCreditNote,
    DataGeneralCreditNotes,
    ElectronicPostmarkSendCreditNote,
    FixedDataCreditNote,
    HeaderCreditNote,
    RetencionCreditNote,
    TrasladoCreditNote,
    XmlSetCreditNote,
    CfdiRelacionado,
)
from domain.repositories.companies.subsidiary import SubsidiariesRepository
from domain.repositories.electronic_postmark.electronic_postmark import (
    ElectronicPostmarkRepository,
)
from domain.repositories.general_public.general_public import GeneralPublicRepository
from domain.repositories.invoice.cat_invoices_outer_id import CatInvoicesOuterIdRepository
from domain.repositories.invoice.invoice_repository import (
    InvoiceBalanceRepository,
    InvoiceRepository,
)
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.get_zip_code import get_zipcode
from domain.utils.replace_to_str import replace_none, replace_to_str, replace_to_str_json
from domain.utils.response_message import OkMessage
from domain.utils.rounder import round_up, round_up_totals, safe_decimal, to_decimal_with_two_places
from domain.utils.status_enums import CatInvoiceTypes, DocumentTypes, Facturas, FlatFeeStatus, Generico, NotasDeCredito, Subjects, Taxes, ProfitabilityDestination, CampaignDetail
from domain.repositories.Contract.contract import ContractRepository

from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.entities.filter import FilterBillingCreditNotes, FilterCreditNotes
from domain.utils.constants import ActionTypes, ErrorCode, Subsidiaries, AJUSTE_DE_INGRESOS, Subjects
from pydantic import ValidationError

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
from domain.repositories.base_repository import BaseRepository
from typing import Optional
from uuid import UUID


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
            email = context["email"]
            credit_note_repository = CreditNoteRepository(session_manager)
            repository = BaseRepository(model=None, session=session_manager.session)
            electronic_postmark_repository = ElectronicPostmarkRepository(session_manager)
            subsidiary_repository = SubsidiariesRepository(CreditNote, session_manager)
            invoice_outer_repository = CatInvoicesOuterIdRepository(session_manager)
            domain_events = []

            credit_note = CreditNote(**data)
            
            # Validar datos fijos
            if not _validate_fixed_data(data.get("credit_note_fixed_data")):
                return Err(getattr(ErrorCode, "MISSING_REQUIRED_FIELDS", ErrorCode.UNEXPECTED_ERROR).value)

            # Procesar detalles de la nota de crédito
            if data.get("credit_note_details"):
                data = _process_credit_note_details(
                    data, credit_note, repository, email, session_manager,
                    electronic_postmark_repository, subsidiary_repository,
                    invoice_outer_repository, credit_note_repository, domain_events, context
                )

            return Ok(f"{OkMessage.CREDIT_NOTE_SUCCESS.value}: {str(data.get('tracking'))}")

    except Exception as e:
        logger.error(f"Error executing action: {e}", exc_info=True)
        return Err(f"{ErrorCode.UNEXPECTED_ERROR.value}:  {e}")


# ---------------- Funciones auxiliares ---------------- #

def _validate_fixed_data(fixed_data):
    if not fixed_data:
        return False
    required_fields = ["cat_regimenfiscal_sat_id", "rfc", "usocfdi_sat", "zip_code"]
    return all(fixed_data.get(field) for field in required_fields)


def _process_credit_note_details(data, credit_note, repository, email, session_manager,
                                 electronic_postmark_repository, subsidiary_repository,
                                 invoice_outer_repository, credit_note_repository, domain_events, context):
    
    data["iva_amount"] = Decimal("0.00")
    data["ieps_amount"] = Decimal("0.00")
    data["iva_amount_withheld"] = Decimal("0.00")
    data["subtotal"] = Decimal("0.00")
    data["total"] = Decimal("0.00")

    for detail in data["credit_note_details"]:
        if not _validate_detail_fields(detail):
            continue

        # Calcular subtotal
        detail["subtotal"] = round(Decimal(detail.get("subtotal", 0)), 2)
        data["subtotal"] += Decimal(detail["subtotal"])
        subtotal = Decimal(detail["subtotal"])

        # Calcular IEPS
        ieps_amount = _calculate_ieps(detail, subtotal, repository)
        data["ieps_amount"] += ieps_amount

        # Calcular IVA
        iva_amount = _calculate_iva(detail, subtotal, credit_note, repository)
        data["iva_amount"] += iva_amount

        # Calcular IVA retenido
        iva_amount_withheld = _calculate_iva_withheld(detail, subtotal, repository)
        data["iva_amount_withheld"] += iva_amount_withheld

        # Calcular total del detalle
        detail["total"] = round(
            Decimal(detail["subtotal"] or 0) +
            Decimal(detail["ieps_amount"] or 0) +
            Decimal(detail["iva_amount"] or 0) -
            Decimal(iva_amount_withheld or 0),
            2
        )
        data["total"] += Decimal(detail["total"])


        #actualizando objeto de dominio con montos finales
    credit_note.subtotal = data["subtotal"]
    credit_note.ieps_amount = data["ieps_amount"]
    credit_note.iva_amount = data["iva_amount"]
    credit_note.iva_amount_withheld = data["iva_amount_withheld"]
    credit_note.total = data["total"]


    # Tracking
    tracking = create_data_set_send(
        credit_note,
        data.get("credit_note_details"),
        data.get("credit_note_fixed_data"),
        data.get("credit_note_invoices"),
        data.get("credit_note_cfdi_relationship"),
        data.get("credit_note_general_public"),
        repository,
        electronic_postmark_repository,
        subsidiary_repository,
        invoice_outer_repository,
        domain_events
    )
    data["tracking"] = tracking
    
    logger.debug("CALL _should_create_order_for_credit_note")
    flag = _should_create_order_for_credit_note(credit_note)
    logger.debug("RETURN _should_create_order_for_credit_note: %s", flag)

    if flag:
        contract_repository = ContractRepository(session_manager)
        create_order(
            credit_note,
            data.get("credit_note_details"),
            data.get("credit_note_fixed_data"),
            data.get("credit_note_invoices")[0].get("invoice_id"),
            contract_repository,
            domain_events
        )

        if domain_events:
            DOMAIN_EVENTS[context["event"]].extend(domain_events)

    if not isinstance(tracking, Err):
        _save_credit_note_related_entities(data, credit_note, email, session_manager, credit_note_repository)
        for detail in data["credit_note_details"]:
            _save_credit_note_detail(detail, email, session_manager)
    else:
        raise Exception(f"{ErrorCode.UNEXPECTED_ERROR.value}: {str(tracking)}")

    return data

def _should_create_order_for_credit_note(credit_note):
    """Revisa si se debe crear una orden para la nota de crédito."""
    logger.debug("ENTER _should_create_order_for_credit_note")

    logger.debug(
    "cmp: str_subj(%r, %s) == AFECT(%r, %s) -> %s | str_subs(%r, %s) != NACIONAL(%r, %s) -> %s",
    str(credit_note.subject_id), type(credit_note.subject_id).__name__,
    Subjects.AFECTACION_DE_INGRESOS.value, type(Subjects.AFECTACION_DE_INGRESOS.value).__name__,
    str(credit_note.subject_id) == Subjects.AFECTACION_DE_INGRESOS.value,
    str(credit_note.subsidiary_id), type(credit_note.subsidiary_id).__name__,
    Subsidiaries.NACIONAL.value, type(Subsidiaries.NACIONAL.value).__name__,
    str(credit_note.subsidiary_id) != Subsidiaries.NACIONAL.value,
)

    if not hasattr(credit_note, "subject_id") or not hasattr(credit_note, "subsidiary_id"):
        logger.error("credit_note is missing required fields: 'subject_id' and/or 'subsidiary_id'")
        raise AttributeError("credit_note must have 'subject_id' and 'subsidiary_id' attributes")

    logger.debug(
        "Comparing str_subject_id=%r vs esperado=%r | str_subsidiary_id=%r vs NACIONAL=%r",
        str(credit_note.subject_id), Subjects.AFECTACION_DE_INGRESOS.value,
        str(credit_note.subsidiary_id), Subsidiaries.NACIONAL.value
    )

    return (
        str(credit_note.subject_id) == Subjects.AFECTACION_DE_INGRESOS.value
        and str(credit_note.subsidiary_id) != Subsidiaries.NACIONAL.value
    )

def _validate_detail_fields(detail):
    required_fields = ["unit_price", "quantity", "subtotal"]
    return all(detail.get(field) is not None for field in required_fields)


def _calculate_ieps(detail, subtotal, repository):
    ieps_amount = Decimal("0.00")
    ieps_id = detail.get("ieps_cat_taxes_id", "")
    if ieps_id:
        ieps_entity = repository.get_data_by_id(CatTaxes, ieps_id)
        rate = Decimal(ieps_entity.tax_number).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        ieps_amount = (subtotal * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        detail["ieps_amount"] = ieps_amount
    return ieps_amount


def _calculate_iva(detail, subtotal, credit_note, repository):
    iva_id = credit_note.iva_cat_taxes_id
    iva_entity = repository.get_data_by_id(CatTaxes, iva_id)
    base_iva = round(Decimal(detail.get("subtotal", 0)) + Decimal(detail.get("ieps_amount", 0)), 2)
    iva_percentage = Decimal(iva_entity.tax_number)
    iva_amount = round(base_iva * iva_percentage, 2)
    detail["iva_amount"] = iva_amount
    return iva_amount


def _calculate_iva_withheld(detail, subtotal, repository):
    iva_amount_withheld = Decimal("0.00")
    iva_withheld_id = detail.get("withheld_iva_cat_taxes_id", "")
    if iva_withheld_id:
        iva_withheld_entity = repository.get_data_by_id(CatTaxes, iva_withheld_id)
        rate = Decimal(iva_withheld_entity.tax_number).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        iva_amount_withheld = (subtotal * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        detail["iva_amount_withheld"] = iva_amount_withheld
    return iva_amount_withheld


def _save_credit_note_detail(detail, email, session_manager):
    credit_note_detail_repository = CreditNoteDetailRepository(session_manager)
    credit_note_detail = CreditNoteDetail(**detail)
    credit_note_detail.created_by = email
    credit_note_detail.updated_by = email
    credit_note_detail_repository.credit_note_detail_add(credit_note_detail)


def _save_credit_note_related_entities(data, credit_note, email, session_manager, credit_note_repository):
    # Guardar nota de crédito
    credit_note.created_by = email
    credit_note.updated_by = email
    credit_note.subtotal = Decimal(credit_note.subtotal)
    credit_note_repository.credit_note_add(credit_note)

    # Guardar facturas relacionadas
    if data.get("credit_note_invoices"):
        _process_credit_note_invoices(data.get("credit_note_invoices"), session_manager, email, credit_note.subsidiary_id)

    # Guardar general public
    if data.get("credit_note_general_public"):
        general_public_repository = GeneralPublicRepository(session_manager)
        credit_note_general_public = GeneralPublic(**data.get("credit_note_general_public"))
        credit_note_general_public.created_by = email
        credit_note_general_public.updated_by = email
        general_public_repository.general_public_add(credit_note_general_public)

    # Guardar fixed data
    if data.get("credit_note_fixed_data"):
        credit_note_fixed_data_repository = CreditNoteFixedDataRepository(session_manager)
        credit_note_fixed_data = CreditNoteFixedData(**data.get("credit_note_fixed_data"))
        credit_note_fixed_data.created_by = email
        credit_note_fixed_data.updated_by = email
        credit_note_fixed_data_repository.credit_note_fixed_data_add(credit_note_fixed_data)

    # Guardar CFDI
    if data.get("credit_note_cfdi_relationship"):
        repository_cfdi_relationship = CFDIRepository(session_manager)
        for cfdi_data in data.get("credit_note_cfdi_relationship"):
            cfdi_relationship = CfdisRelationship(**cfdi_data)
            cfdi_relationship.created_by = email
            cfdi_relationship.updated_by = email
            cfdi_relationship.is_cancellation = True
            cfdi_relationship.object_status_id = Generico.ACTIVO.value
            repository_cfdi_relationship.cfdi_add_relationship(cfdi_relationship)

        credit_note_query = select(CreditNote).where(
            CreditNote.credit_note_id == data.get("credit_note_id")
        )
        credit_note = session_manager.session.exec(credit_note_query).one()
        credit_note.object_status_id = NotasDeCredito.POR_APLICAR.value
        session_manager.session.add(credit_note)

    # Calcular balance final
    credit_note.balance = credit_note_repository.calc_credit_note_balance(str(credit_note.credit_note_id))
    session_manager.session.add(credit_note)


def _process_credit_note_invoices(invoices, session_manager, email,  subsidiary_id: Optional[UUID] = None):
    def _handle_flat_fee(flat_fee_invoice_relation, flat_fee_data):
        if flat_fee_invoice_relation and flat_fee_data:
            flat_fee_invoice_relation.object_status_id = Generico.INACTIVO.value
            flat_fee_data.object_status_id = FlatFeeStatus.ACTIVO.value
            session_manager.session.add(flat_fee_invoice_relation)
            session_manager.session.add(flat_fee_data)

    def _handle_other_income(other_income_invoice_relation, other_incomes_details_data):
        if other_income_invoice_relation and other_incomes_details_data:
            other_income_invoice_relation.object_status_id = Generico.INACTIVO.value
            other_incomes_details_data.is_invoiced = False
            session_manager.session.add(other_income_invoice_relation)
            session_manager.session.add(other_incomes_details_data)
            
    def _update_invoice_status(selected_invoice, balance, subtotal_related, total_related, 
                               credit_notes_invoice, type_invoice, 
                               flat_fee_invoice_relation, flat_fee_data, 
                               other_income_invoice_relation, other_incomes_details_data,  subsidiary_id: Optional[UUID] = None):
    
        sid: Optional[UUID] = subsidiary_id or None


        if balance <= 0 or balance == subtotal_related:
            selected_invoice.object_status_id = Facturas.PAGADA.value
            if (
                sid is not None
                and selected_invoice.subtotal == credit_notes_invoice
                and str(sid) != Subsidiaries.NACIONAL.value
            ):
                _handle_flat_fee(flat_fee_invoice_relation, flat_fee_data)

            if (
                sid is not None
                and type_invoice == CatInvoiceTypes.OTROS_INGRESOS.value
                and str(sid) != Subsidiaries.NACIONAL.value
            ):
                _handle_other_income(other_income_invoice_relation, other_incomes_details_data)
        elif balance == total_related:
            selected_invoice.object_status_id = Facturas.PENDIENTE_DE_PAGO.value
        elif balance > 0 and total_related < balance:
            selected_invoice.object_status_id = Facturas.PAGADA_PARCIALMENTE.value
            
    for invoice_data in invoices:
        credit_note_invoice_repository = CreditNoteInvoiceRepository(session_manager)
        credit_note_invoice = CreditNoteInvoice(**invoice_data)
        credit_note_invoice.created_by = email
        credit_note_invoice.updated_by = email
        credit_note_invoice_repository.add_credit_note_invoice(credit_note_invoice)
        invoice_id = invoice_data.get("invoice_id")
        credit_notes_invoice = credit_note_invoice_repository.invoice_be_paid_only_with_credit_notes(invoice_id)

        flat_fee_data = None
        ffir = select(FlatFeeInvoices).where(FlatFeeInvoices.invoice_id == invoice_id)
        flat_fee_invoice_relation = session_manager.session.exec(ffir).first()
        if flat_fee_invoice_relation:
            flat_fee_data = session_manager.session.get(FlatFees, flat_fee_invoice_relation.flat_fee_id)

        other_incomes_details_data = None
        oii = select(OtherIncomeInvoice).where(OtherIncomeInvoice.invoice_id == invoice_id)
        other_income_invoice_relation = session_manager.session.exec(oii).first()
        if other_income_invoice_relation:
            other_incomes_details_data = session_manager.session.get(
                OtherIncomeDetail, other_income_invoice_relation.other_income_detail_id
            )

        invoiceRepository = InvoiceRepository(Invoices, session_manager.session)
        invoice_type = invoiceRepository.get_invoice_types(invoice_id)
        type_invoice = invoice_type[0] if invoice_type else None

        selected_invoice = session_manager.session.get(Invoices, invoice_id)
        if selected_invoice:
            invoice_balance = InvoiceBalanceRepository(session_manager.session).calc_invoice_balance(invoice_id)

            if invoice_balance is None:
                continue
            balance, total = invoice_balance
            balance = to_decimal_with_two_places(balance) if balance is not None else Decimal("0.00")
            total = to_decimal_with_two_places(total)
            total_related = to_decimal_with_two_places(invoice_data.get("total_related", "0"))
            subtotal_related = to_decimal_with_two_places(invoice_data.get("subtotal_related", "0"))

            invoice_balance_column = Decimal(selected_invoice.balance or 0.00) - Decimal(total_related)
            selected_invoice.balance = invoice_balance_column

            _update_invoice_status(
                selected_invoice, balance, subtotal_related, total_related,
                credit_notes_invoice, type_invoice,
                flat_fee_invoice_relation, flat_fee_data,
                other_income_invoice_relation, other_incomes_details_data,
                subsidiary_id
            )
                
            session_manager.session.add(selected_invoice)
            session_manager.session.commit()

        
def create_data_set_send(
    credit_note,
    credit_note_details,
    credit_note_fixed_data,
    credit_note_invoices,
    credit_note_cfdi_relationship,
    credit_note_general_public,
    repository,
    electronic_postmark_repository,
    subsidiary_repository,
    invoice_outer_repository,
    domain_events
):
    try:
        # Variables base
        is_exento = credit_note.iva_cat_taxes_id == Taxes.EXENTO.value
        ieps_to_head = False
        whitheld_to_head = False
        tasa_cuota_ieps_value = None
        tasa_cuota_value = None
        description = None
        regimen_fiscal, moneda_entity, iva_entity, forma_pago_entity, metodo_pago_entity, company_entity, regimen_fiscal_entity_company = _load_entities(
            repository, credit_note, credit_note_fixed_data
        )

        # General Public
        generalPublic = _build_general_public(credit_note_general_public, repository)
        
        # Client Data
        client = _build_client_data(credit_note_fixed_data, regimen_fiscal)
        
        # Body (Detalles de la NC)
        body_set, impuestos, retencion, ieps_to_head, whitheld_to_head, tasa_cuota_ieps_value, tasa_cuota_value, description = \
            _process_details(
                credit_note_details, repository, iva_entity, is_exento, credit_note, ieps_to_head, whitheld_to_head, tasa_cuota_ieps_value, tasa_cuota_value, description
            )
        
        # Impuestos a nivel encabezado
        _process_header_taxes(
            credit_note, iva_entity, impuestos, retencion,
            ieps_to_head, whitheld_to_head, tasa_cuota_ieps_value, tasa_cuota_value, is_exento
        )
        
        # CFDI Relacionados
        related_cfdi = _process_related_cfdi(
            credit_note, credit_note_invoices, credit_note_cfdi_relationship,
            repository
        )
        if isinstance(related_cfdi, Err):
            return related_cfdi
        
        # Header
        header = _build_header(
            credit_note, description, moneda_entity, iva_entity,
            forma_pago_entity, metodo_pago_entity, company_entity,
            regimen_fiscal_entity_company, repository, subsidiary_repository,
            invoice_outer_repository, client, impuestos, retencion,
            related_cfdi, generalPublic, credit_note_fixed_data, is_exento
        )
        
        # Electronic Postmark
        electronic_postmark_transfer, electronic_next_val = _build_electronic_postmark(
            credit_note, electronic_postmark_repository
        )

        final_result = {
            "electronic_postmark": electronic_postmark_transfer,
            "header": header,
            "body": body_set,
        }

        xml_set = XmlSetCreditNote(**final_result)
        payload = deep_type_to_string(xml_set.model_dump())
        logger.debug("NC xml_set payload: %s", payload) 

        try:
            DOMAIN_EVENTS[DomainEvents.CREDIT_NOTE_CREATE_IN][0]["data"] = payload
        except Exception:
            logger.warning("No se pudo actualizar DOMAIN_EVENTS[credit-note.create.in] con el payload", exc_info=True)

        return electronic_next_val
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return Err(f"Unexpected error: {str(e)}")

def _load_entities(repository, credit_note, credit_note_fixed_data):
    regimen_fiscal_id = credit_note_fixed_data.get("cat_regimenfiscal_sat_id")
    regimen_fiscal = repository.get_data_by_id(CatRegimenfiscalSat, regimen_fiscal_id)

    moneda_entity = repository.get_data_by_id(CatMonedaSat, credit_note.moneda_sat_id)
    iva_entity = repository.get_data_by_id(CatTaxes, credit_note.iva_cat_taxes_id)
    forma_pago_entity = repository.get_data_by_id(CatFormaPagoSat, credit_note.cat_formapago_sat_id)
    metodo_pago_entity = repository.get_data_by_id(CatMetodoPagoSat, credit_note.cat_metodopago_sat_id)
    company_entity = repository.get_data_by_id(Company, credit_note.company_id)

    regimen_fiscal_entity_company = repository.get_data_by_id(
        CatRegimenfiscalSat, company_entity.regimen_fiscal_id
    )

    return regimen_fiscal, moneda_entity, iva_entity, forma_pago_entity, metodo_pago_entity, company_entity, regimen_fiscal_entity_company


def _build_general_public(credit_note_general_public, repository):
    if credit_note_general_public and credit_note_general_public.get("general_public_id"):
        meses_entity = repository.get_data_by_id(
            CatMesesSat, credit_note_general_public.get("cat_meses_sat_id")
        )
        perioricidad_entity = repository.get_data_by_id(
            CatPeriodicidadSat, credit_note_general_public.get("cat_periodicidad_sat_id")
        )
        return DataGeneralCreditNotes(
            meses=meses_entity.meses_sat,
            perioricidad=perioricidad_entity.periodicidad_sat,
            year=credit_note_general_public.get("year"),
        )
    return {}

def _build_client_data(credit_note_fixed_data, regimen_fiscal):
    client_fixed_data = {
        "name": credit_note_fixed_data.get("name"),
        "short_name": credit_note_fixed_data.get("short_name"),
        "rfc": credit_note_fixed_data.get("rfc"),
        "email": "",
        "usocfdi_sat": credit_note_fixed_data.get("usocfdi_sat"),
        "colonia": credit_note_fixed_data.get("locality", ""),
        "codigo_postal": credit_note_fixed_data.get("zip_code"),
        "calle": credit_note_fixed_data.get("street", ""),
        "numero_exterior": credit_note_fixed_data.get("outdoor_number", ""),
        "numero_interior": credit_note_fixed_data.get("indoor_number", ""),
        "pais": credit_note_fixed_data.get("country"),
        "regimen_fiscal": regimen_fiscal.regimenfiscal_sat,
        "estado": credit_note_fixed_data.get("state", ""),
        "localidad": credit_note_fixed_data.get("locality", ""),
        "municipio": credit_note_fixed_data.get("borough", ""),
    }
    return FixedDataCreditNote(**client_fixed_data)

def _process_details(
    credit_note_details, repository, iva_entity, is_exento, credit_note,
    ieps_to_head, whitheld_to_head, tasa_cuota_ieps_value, tasa_cuota_value, description
):
    body = {}
    traslado_concepto_body_set = []
    retencionBody = []
    body_set = []
    impuestos = []
    retencion = []
    renglon = 1
    def build_traslado_concepto(detail, base):
        return TrasladoCreditNote(
            tasa_cuota="" if is_exento else str(iva_entity.tax_number),
            base=f"{base}",
            importe="" if is_exento else f'{Decimal(detail.get("iva_amount")):.2f}',
            factor="Exento" if is_exento else "Tasa",
            impuesto="002",
            codigo_multiple="TrasladoConcepto",
        )

    def build_traslado_ieps(detail, ieps_entity):
        return TrasladoCreditNote(
            tasa_cuota=str(ieps_entity.tax_number),
            base=f"{Decimal(detail.get('subtotal')):.2f}",
            importe=f"{Decimal(detail.get('ieps_amount')):.2f}",
            factor="Tasa",
            impuesto="003",
            codigo_multiple="TrasladoConcepto"
        )

    def build_retencion_body(detail, vat_withheld_entity):
        return RetencionCreditNote(
            tasa_cuota=str(vat_withheld_entity.tax_number),
            base=f"{Decimal(detail.get('subtotal')):.2f}",
            importe=f"{Decimal(detail.get('iva_amount_withheld') or 0):.2f}",
            codigo_multiple="RetencionConcepto",
            factor="Tasa",
            impuesto="002"
        )

    body_set, impuestos, retencion = [], [], []
    description = None

    for detail in credit_note_details:
        traslado_concepto_body_set, retencionBody = [], []
        description = detail.get("description")
        clave_unidad_entity = repository.get_data_by_id(CatClaveunidadSat, detail["cat_claveunidad_sat_id"])
        producto_servicio_entity = repository.get_data_by_id(CatProductosServiciosSat, detail["cat_producto_servicio_id"])
        base = (Decimal(detail.get('subtotal', 0) or 0) + Decimal(detail.get('ieps_amount', 0) or 0)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        traslado_concepto_body_set.append(build_traslado_concepto(detail, base))

        if detail.get("ieps_cat_taxes_id"):
            ieps_entity = repository.get_data_by_id(CatTaxes, detail["ieps_cat_taxes_id"])
            tasa_cuota_ieps_value = str(ieps_entity.tax_number)
            if Decimal(detail.get("ieps_amount", 0)) > 0:
                ieps_to_head = True
                traslado_concepto_body_set.append(build_traslado_ieps(detail, ieps_entity))

        if detail.get("withheld_iva_cat_taxes_id"):
            vat_withheld_entity = repository.get_data_by_id(CatTaxes, detail["withheld_iva_cat_taxes_id"])
            tasa_cuota_value = str(vat_withheld_entity.tax_number)
            whitheld_to_head = True
            retencionBody.append(build_retencion_body(detail, vat_withheld_entity))

        body = BodyCreditNote(
            objeto_impuesto=iva_entity.objeto_impuesto,
            comentario=description,
            cuenta_predial="",
            cantidad=f"{Decimal(detail.get('quantity')):.2f}",
            concepto=description,
            importe=f"{Decimal(detail.get('subtotal')):.2f}",
            descripcion=description,
            precio_unitario=f"{Decimal(detail.get('unit_price')):.2f}",
            unidad_medida_m_u=clave_unidad_entity.description,
            producto_servicio=producto_servicio_entity.cat_producto_servicio,
            unidad_medida=clave_unidad_entity.claveunidad_sat,
            renglon=str(renglon),
            traslado=traslado_concepto_body_set,
            retencion=retencionBody,
        )
            
        renglon += 1
        body_set.append(body)
        
    return body_set, impuestos, retencion, ieps_to_head, whitheld_to_head, tasa_cuota_ieps_value, tasa_cuota_value, description

def _process_header_taxes(credit_note, iva_entity, impuestos, retencion,
            ieps_to_head, whitheld_to_head, tasa_cuota_ieps_value, tasa_cuota_value, is_exento):
    base_header = (Decimal(credit_note.subtotal or 0) + Decimal(credit_note.ieps_amount or 0)).quantize(
        Decimal('0.01'), rounding=ROUND_HALF_UP
    )
    traslado_header_set = TrasladoCreditNote(
        tasa_cuota=str(iva_entity.tax_number),
        base = f"{base_header}",
        importe=str(round_up_totals(safe_decimal(credit_note.iva_amount))),
        factor="Exento" if is_exento else "Tasa",
        impuesto="002",
        codigo_multiple="TrasladoConcepto"
    )
    impuestos.append(traslado_header_set)

    if ieps_to_head:
        traslado_header_set = TrasladoCreditNote(
            tasa_cuota=tasa_cuota_ieps_value,
            base=f"{Decimal(credit_note.subtotal):.2f}",
            importe=str(round_up_totals(safe_decimal(credit_note.ieps_amount))),
            factor="Tasa",
            impuesto="003",
            codigo_multiple="TrasladoConcepto",
        )
        impuestos.append(traslado_header_set)

    if whitheld_to_head:
        #retencion_header_set = TrasladoCreditNote(
        retencion_header_set = RetencionCreditNote(
                tasa_cuota=tasa_cuota_value,
            base =f"{Decimal(credit_note.subtotal):.2f}",
            importe=str(round_up_totals(safe_decimal(credit_note.iva_amount_withheld))),
            factor="Tasa",
            impuesto="002",
            codigo_multiple="RetencionConcepto"
        )
        retencion.append(retencion_header_set)

def _process_related_cfdi(credit_note, credit_note_invoices, credit_note_cfdi_relationship,
            repository):
    related_cfdi = []
    for invoice in credit_note_invoices:
        relation_type_id = credit_note.cat_tiporelacion_sat_id
        relation_type_entity = repository.get_data_by_id(
            CatTiporelacionSat, relation_type_id
        )

        cfdi_id = invoice.get("invoice_id")
        if cfdi_id:
            electronic_postmark_entity = repository.get_data_by_cfdi_id(
                ElectronicPostmark, cfdi_id
            )
            
            if not electronic_postmark_entity or not electronic_postmark_entity.uuid_postmark:
                return Err(ErrorCode.MISSING_UUID_POSTMARK.value)

            related_cfdi.append(
                CfdiRelacionado(
                    uuid_postmark=str(electronic_postmark_entity.uuid_postmark),
                    relation_type=relation_type_entity.tiporelacion_sat,
                )
            )

    if credit_note_cfdi_relationship:
        for creditNote_cfdi in credit_note_cfdi_relationship:
            relation_type_id = creditNote_cfdi.get("cat_tiporelacion_sat_id")
            relation_type_entity = repository.get_data_by_id(
                CatTiporelacionSat, relation_type_id
            )
            cfdi_id =creditNote_cfdi.get("related_document_id")
            electronicPostmark_entity = repository.get_data_by_cfdi_id(
                ElectronicPostmark, cfdi_id
            )
            
            if not electronicPostmark_entity or not electronicPostmark_entity.uuid_postmark:
                return Err(ErrorCode.MISSING_UUID_POSTMARK.value)

            related_cfdi.append(
                CfdiRelacionado(
                    uuid_postmark=str(electronicPostmark_entity.uuid_postmark),
                    relation_type=relation_type_entity.tiporelacion_sat,
                )
            )
    return related_cfdi

def _build_header(credit_note, description, moneda_entity, iva_entity,
            forma_pago_entity, metodo_pago_entity, company_entity,
            regimen_fiscal_entity_company, repository, subsidiary_repository,
            invoice_outer_repository, client, impuestos, retencion,
            related_cfdi, generalPublic, credit_note_fixed_data,is_exento
        ):
    serie_id = credit_note.cat_serie_id
    serie_entity = repository.get_data_by_id(CatSeries, serie_id)
    rfc = credit_note_fixed_data.get("rfc")
    company_id = credit_note.company_id
    subsidiary_id = credit_note.subsidiary_id
    zip_code_company = company_entity.zip_code
    cp = credit_note_fixed_data.get("zip_code")
    
    header_data = {
        "total": f"{Decimal(credit_note.total):.2f}",
        "tipo_cambio": f"{Decimal(credit_note.exchange_rate):.2f}",
        "subtotal": f"{Decimal(credit_note.subtotal):.2f}",
        "observaciones": description,
        "moneda": moneda_entity.short_name,
        "procesoId": str(1),
        "iva": "" if is_exento else ("0" if Decimal(credit_note.iva_amount or 0) == 0 else f"{Decimal(credit_note.iva_amount or 0):.2f}"),
        "ivapct": "" if is_exento else str(int(iva_entity.tax_percentage)),
        "forma_pago": forma_pago_entity.formapago_sat if forma_pago_entity else "99",
        "metodo_pago": metodo_pago_entity.short_name,
        "id_direccion_emision": str(serie_entity.sender_address_id) if serie_entity.sender_address_id is not None else "",
        "serie": serie_entity.short_name,
        "regimen_fiscal_emisor": regimen_fiscal_entity_company.regimenfiscal_sat,
        "domicilio_fiscal_receptor":replace_none(get_zipcode(subsidiary_repository,
                                                                rfc, 
                                                                company_id,
                                                                subsidiary_id,
                                                                zip_code_company,
                                                                cp
                                                            )),
        "lugar_expedicion": company_entity.zip_code,
        "num_cta_pago": "",
        "ri": company_entity.ri,
        "id_externo": replace_none(invoice_outer_repository.get_invoice_outer_value(credit_note.company_id,
                                                                                    credit_note_fixed_data.get("customer_id"),
                                                                                    credit_note_fixed_data.get("cie_sap"))),
        "total_traslados": f"{Decimal(credit_note.iva_amount or 0) + Decimal(credit_note.ieps_amount or 0):.2f}",
        "total_retenidos": replace_none(
            str(round_up_totals(safe_decimal(credit_note.iva_amount_withheld))), ""
        ),
        "incluir_domicilio_pdf": "",
        "cfdiTipoRelacion": '',
        "fixed_data": client,
        "traslado": impuestos,
        "retencion": retencion,
        "related_cfdi": related_cfdi,
        "data_general_data": generalPublic,
    }

    header = HeaderCreditNote(**header_data)
    return header
    
def _build_electronic_postmark(
            credit_note, electronic_postmark_repository
    ):
    id = credit_note.credit_note_id
    document_type_id = DocumentTypes.NOTA_CREDITO.value

    data_electronic_postmark, electronic_next_val = (
        electronic_postmark_repository.generate_electronic_postmark_data(
            id, document_type_id
        )
    )
    electronic_postmark_transfer = ElectronicPostmarkSendCreditNote(
        cfdi_id=data_electronic_postmark["cfdi_id"],
        electronic_postmark_id=data_electronic_postmark["electronic_postmark_id"],
        tracking_folio=data_electronic_postmark["tracking_folio"],
    )
    return electronic_postmark_transfer, electronic_next_val

def create_order(
    credit_note,
    credit_note_details,
    credit_note_fixed_data,
    invoice_id,
    contract_repository,
    domain_events
):
    try:
        contracts = contract_repository.get_contracts_and_invoice(invoice_id)

        if contracts and len(contracts) > 0:
            contract_id, business_area_id = contracts[0]
        else:
            contract_id, business_area_id = None, None

        other_incomes_details_list = []
        for detail in (credit_note_details or []):
            subtotal = Decimal(detail.get("subtotal", 0))
            if subtotal == 0:
                continue

            other_incomes_details_list.append({
                "other_income_detail_id": uuid7(),
                "other_income_detail_date": credit_note.credit_note_date,
                "other_income_detail_amount": f"-{subtotal:.2f}",

                "program_id": None,
                "cat_program_section_id": None,
                "cat_coverage_type_id": None,
                "channel_id": None,
                "cat_network_id": None,
                "cat_country_id": None,
                "cat_state_id": None,
                "description": AJUSTE_DE_INGRESOS,
                "object_status_id": Generico.ACTIVO.value,
                "accounting_date": None,
                "cat_transmitter_id": None,
                "center_cost": None,
                "sap_account_id": None,
                "profit_amount": None,
                "accounting_document_number": None
            })

        if not other_incomes_details_list:
            other_incomes_details_list = [{
                "other_income_detail_id": uuid7(),
                "other_income_detail_date": credit_note.credit_note_date,
                "other_income_detail_amount": f"-{Decimal(credit_note.total):.2f}",
                "program_id": None,
                "cat_program_section_id": None,
                "cat_coverage_type_id": None,
                "channel_id": None,
                "cat_network_id": None,
                "cat_country_id": None,
                "cat_state_id": None,
                "description": AJUSTE_DE_INGRESOS,
                "object_status_id": Generico.ACTIVO.value,
                "accounting_date": None,
                "cat_transmitter_id": None,
                "center_cost": None,
                "sap_account_id": None,
                "profit_amount": None,
                "accounting_document_number": None
            }]

        data_json =  {
            "customer_id": credit_note.customer_id,
            "begin_date": credit_note.credit_note_date,
            "end_date": credit_note.credit_note_date,
            "order_id": uuid7(),
            "other_income_id": uuid7(),
            "campaign_detail_id": CampaignDetail.DEFAULT.value,
            "subsidiary_id": credit_note.subsidiary_id,
            "business_area_id": business_area_id,
            "cat_other_incomes_type_id": CatInvoiceTypes.OTROS_INGRESOS.value,
            "total_amount": f"-{Decimal(credit_note.total):.2f}",
            "description": AJUSTE_DE_INGRESOS,
            "external_id": None,
            "contract_integration_id": contract_id,
            "cat_moneda_sat_id": credit_note.moneda_sat_id,
            "cat_tax_id": credit_note.iva_cat_taxes_id,
            "object_status_id": Generico.ACTIVO.value,
            "cat_profitability_destination_id": ProfitabilityDestination.LOCALES.value,
            "is_timbre_prensa": None,
            "special_event_id": None,
            "credit_note_id": credit_note.credit_note_id,
            "credit_note_folio": credit_note_fixed_data.get("formatted_folio", None),
            "channel_group_id": None,
            "is_invoice": None,
            "other_incomes_details": other_incomes_details_list
        }
      
        logger.info(f"{data_json}")

        domain_events.append({
            "event": "sales.other_incomes.create.in",
            "data": replace_to_str_json(data_json)
        })

        logger.info(f"domain_events contenido: {str(domain_events)}")

    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return Err(f"Unexpected error: {str(e)}")

@register_action("billing-collect.credit-note.search.in")
def search_credit_note(data, context):
    try:
        page = data.get("page", 1)
        page_size = data.get("page_size", 40)

        with SessionManager() as session_manager:
            credit_note_repository = CreditNoteRepository(session_manager)

            match (data.get("action_type")):
                case ActionTypes.CREDIT_NOTES_SEARCH.value:
                    try:
                        filter = FilterCreditNotes(**data["filter_credit_notes"])
                    except ValidationError as e:
                        logger.error(f"Filter validation failed: {e}", exc_info=True)
                        return Err(ErrorCode.SUBSIDIARY_NOT_FOUND.value)

                    return Ok(credit_note_repository.credit_note_search(filter, page, page_size))

                case ActionTypes.CFDI_RELATIONSHIP_SEARCH.value:
                    filter = FilterBillingCreditNotes(**data["filter_billing"])
                    is_filtered_search = True
                    return Ok(credit_note_repository.credit_note_cfdi_search(
                        filter, is_filtered_search, page, page_size
                    ))
                case _: 
                    return Err(ErrorCode.CASE_NOT_VALID.value)
    except Exception as e:
        logger.error(f"Error executing action: {e}", exc_info=True)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)


@register_action("billing-collect.credit-note-invoices.search.in")
def search_credit_note_invoices(data, context):
    try:
        with SessionManager() as session_manager:
            repository = CreditNoteRepository(session_manager)
            filter = FilterCreditNotes(**data)
            results = repository.get_search_credit_notes_invoices(filter)

            if results == None or len(results) == 0:
                return Ok([]) 

            formatted_results = [
                replace_to_str(
                    {column: getattr(result, column) for column in result._fields}
                )
                for result in results
            ]

            return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.credit-note-invoice.list.in")
def invoices_list(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)
            filter=FilterBillingCreditNotes(**data)
            return Ok(repository.get_invoices_for_credit_notes(filter))
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.type-relationship-by-document.get.in")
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
