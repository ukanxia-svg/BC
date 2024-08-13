import logging
from result import Ok, Err
from sqlmodel import select
from application.events_manager import DOMAIN_EVENTS
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_meses_sat import CatMesesSat
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_periodicidad_sat import CatPeriodicidadSat
from domain.entities.catalogs.cat_productos_servicios_sat import (
    CatProductosServiciosSat,
)
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_tiporelacion_sat import CatTiporelacionSat
from domain.entities.companies.company import Company
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.invoice.invoices import Invoices
from domain.entities.multi_pac.xml_set import ElectronicPostmarkSend, FixedData
from domain.entities.multi_pac.xml_set_credit_notes import (
    BodyCreditNote,
    DataGeneralCreditNotes,
    HeaderCreditNote,
    RetencionConcept,
    RetencionCreditNote,
    TrasladoConcept,
    TrasladoCreditNote,
    XmlSetCreditNote,
    CfdiRelacionado,
)
from domain.repositories.electronic_postmark.electronic_postmark import (
    generate_electronic_postmark_data,
)
from domain.repositories.general_public.general_public import GeneralPublicRepository
from domain.repositories.invoice.invoice_repository import (
    InvoiceBalanceRepository,
    InvoiceRepository,
)
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.replace_to_str import replace_to_str
from domain.utils.response_message import OkMessage
from domain.utils.status_enums import DocumentTypes, Facturas, NotasDeCredito
from infrastructure import session_manager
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
from domain.repositories.base_repository import BaseRepository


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
            ieps_amount = 0

            credit_note_repository = CreditNoteRepository(session_manager)
            repository = BaseRepository(model=None, session=session_manager.session)
            credit_note = CreditNote(**data)
            credit_note.created_by = email
            credit_note.updated_by = email
            credit_note.subtotal = float(credit_note.subtotal)

            credit_note_repository.credit_note_add(credit_note)

            if data.get("credit_note_details"):
                for detail in data["credit_note_details"]:
                    if all(
                        detail.get(field) is not None
                        for field in [
                            "unit_price",
                            "quantity",
                            "subtotal",
                            "iva_amount",
                        ]
                    ):
                        data["ieps_amount"] = float(data.get("ieps_amount", 0))
                        ieps_amount = float(detail.get("ieps_amount", 0))

                        detail["subtotal"] = detail["unit_price"] * detail["quantity"]
                        data["subtotal"] = float(data["subtotal"]) + detail["subtotal"]

                        detail["iva_amount"] = detail["subtotal"] * (
                            detail["iva_amount"] / 100
                        )
                        data["iva_amount"] += detail["iva_amount"]

                        detail["ieps_amount"] = ieps_amount
                        data["ieps_amount"] += detail["ieps_amount"]

                        detail["total"] = detail["subtotal"] + detail["iva_amount"]
                        data["total"] += detail["total"]

                        credit_note_detail_repository = CreditNoteDetailRepository(
                            session_manager
                        )
                        credit_note_detail = CreditNoteDetail(**detail)
                        credit_note_detail.created_by = email
                        credit_note_detail.updated_by = email

                        credit_note_detail_repository.credit_note_detail_add(
                            credit_note_detail
                        )

            if data.get("credit_note_invoices"):
                for invoice_data in data.get("credit_note_invoices"):
                    credit_note_invoice_repository = CreditNoteInvoiceRepository(
                        session_manager
                    )
                    credit_note_invoice = CreditNoteInvoice(**invoice_data)
                    credit_note_invoice.created_by = email
                    credit_note_invoice.updated_by = email
                    credit_note_invoice_repository.add_credit_note_invoince(
                        credit_note_invoice
                    )

                    invoice_id = invoice_data.get("invoice_id")
                    selected_invoice = session_manager.session.get(Invoices, invoice_id)
                    if selected_invoice:
                        invoice_balance = InvoiceBalanceRepository(
                            SessionManager().session
                        ).calc_invoice_balance(invoice_id)

                        if invoice_balance is None:
                            selected_invoice.object_status_id = (
                                Facturas.PENDIENTE_DE_PAGO.value
                            )
                        else:
                            balance, total = invoice_balance
                            total = float(total)
                            if balance is None:
                                selected_invoice.object_status_id = (
                                    Facturas.PENDIENTE_DE_PAGO.value
                                )
                            elif balance <= 0:
                                selected_invoice.object_status_id = (
                                    Facturas.PAGADA.value
                                )
                            elif balance < total:
                                selected_invoice.object_status_id = (
                                    Facturas.PAGADA_PARCIALMENTE.value
                                )

                        session_manager.session.add(selected_invoice)
                    else:
                        Err(ErrorCode.UNEXPECTED_ERROR.value)

            if data.get("credit_note_general_public"):
                general_public_repository = GeneralPublicRepository(session_manager)
                credit_note_general_public = GeneralPublic(
                    **data.get("credit_note_general_public")
                )
                credit_note_general_public.created_by = email
                credit_note_general_public.updated_by = email
                general_public_repository.general_public_add(credit_note_general_public)

            if data.get("credit_note_fixed_data"):
                credit_note_fixed_data_repository = CreditNoteFixedDataRepository(
                    session_manager
                )
                credit_note_fixed_data = CreditNoteFixedData(
                    **data.get("credit_note_fixed_data")
                )
                credit_note_fixed_data.created_by = email
                credit_note_fixed_data.updated_by = email
                credit_note_fixed_data_repository.credit_note_fixed_data_add(
                    credit_note_fixed_data
                )

                repository_cfdi_relationship = CFDIRepository(session_manager)
            if data.get("credit_note_cfdi_relationship"):
                for cfdi_data in data.get("credit_note_cfdi_relationship"):
                    cfdi_relationship = CfdisRelationship(**cfdi_data)
                    cfdi_relationship.created_by = email
                    cfdi_relationship.updated_by = email
                    repository_cfdi_relationship.cfdi_add_relationship(
                        cfdi_relationship
                    )

                credit_note_query = select(CreditNote).where(
                    CreditNote.credit_note_id == data.get("credit_note_id")
                )
                credit_note = session_manager.session.exec(credit_note_query).one()
                credit_note.object_status_id = NotasDeCredito.ENV_CANCELACION.value
                session_manager.session.add(credit_note)

            create_data_set_send(
                credit_note,
                data.get("credit_note_details"),
                data.get("credit_note_fixed_data"),
                data.get("credit_note_invoices"),
                data.get("credit_note_cfdi_relationship"),
                data.get("credit_note_general_public"),
                repository,
            )

            return Ok(OkMessage.SUCCESSFUL_OPERATION.value)
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)


def create_data_set_send(
    credit_note,
    credit_note_details,
    credit_note_fixed_data,
    credit_note_invoices,
    credit_note_cfdi_relationship,
    credit_note_general_public,
    repository,
):
    try:
        regimen_fiscal_id = credit_note_fixed_data.get("cat_regimenfiscal_sat_id")
        regimen_fiscal = repository.get_data_by_id(
            CatRegimenfiscalSat, regimen_fiscal_id
        )

        moneda_id = credit_note.moneda_sat_id
        moneda_entity = repository.get_data_by_id(CatMonedaSat, moneda_id)

        iva_id = credit_note.iva_cat_taxes_id
        iva_entity = repository.get_data_by_id(CatTaxes, iva_id)

        forma_pago_id = credit_note.cat_formapago_sat_id
        forma_pago_entity = repository.get_data_by_id(CatFormaPagoSat, forma_pago_id)

        metodo_pago_id = credit_note.cat_metodopago_sat_id
        metodo_pago_entity = repository.get_data_by_id(CatMetodoPagoSat, metodo_pago_id)

        company_ids = credit_note.company_id
        company_entity = repository.get_data_by_id(Company, company_ids)
        regimen_fiscal_id_company = company_entity.regimen_fiscal_id
        regimen_fiscal_entity_company = repository.get_data_by_id(
            CatRegimenfiscalSat, regimen_fiscal_id_company
        )

        zip_code_value = getattr(credit_note_fixed_data, "zip_code", "")

        description = None
        quantity = None
        unit_price = None
        iva_amount_withheld = None
        impuestos = []
        related_cfdi = []
        impuestosConcept = []
        ieps_arr_details = []
        importe_ieps = 0.0
        retencion = []
        retencionConcept = []
        generalPublic = None

        if (
            credit_note_general_public is not None
            and credit_note_general_public.general_public_id
        ):
            meses_id = credit_note_general_public.cat_meses_sat_id
            meses_entity = repository.get_data_by_id(CatMesesSat, meses_id)

            perioricidad_id = credit_note_general_public.cat_periodicidad_sat_id
            perioricidad_entity = repository.get_data_by_id(
                CatPeriodicidadSat, perioricidad_id
            )

            generalPublic = DataGeneralCreditNotes(
                meses=meses_entity.short_name,
                perioricidad=perioricidad_entity.periodicidad_sat,
                year=credit_note_general_public.year,
            )

        client_fixed_data = {
            "name": credit_note_fixed_data.get("name", ""),
            "short_name": credit_note_fixed_data.get("short_name", ""),
            "rfc": credit_note_fixed_data.get("rfc", ""),
            "email": "",
            "idExterior": "",
            "usocfdi_sat": credit_note_fixed_data.get("usocfdi_sat", ""),
            "colonia": credit_note_fixed_data.get("locality", ""),
            "codigo_postal": credit_note_fixed_data.get("zip_code", ""),
            "calle": credit_note_fixed_data.get("street", ""),
            "numero_exterior": credit_note_fixed_data.get("outdoor_number", ""),
            "numero_interior": credit_note_fixed_data.get("indoor_number", ""),
            "pais": credit_note_fixed_data.get("country", ""),
            "regimen_fiscal": regimen_fiscal.name,
            "estado": credit_note_fixed_data.get("state", ""),
            "localidad": credit_note_fixed_data.get("locality", ""),
            "municipio": credit_note_fixed_data.get("borough", ""),
        }

        client = FixedData(**client_fixed_data)

        for detail in credit_note_details:
            clave_unidad_id = detail["cat_claveunidad_sat_id"]
            producto_servicio_id = detail["cat_producto_servicio_id"]

            clave_unidad_entity = repository.get_data_by_id(
                CatClaveunidadSat, clave_unidad_id
            )
            producto_servicio_entity = repository.get_data_by_id(
                CatProductosServiciosSat, producto_servicio_id
            )

            description = detail["description"]
            iva_amount_withheld = detail.get("iva_amount_withheld", 0) or 0
            unit_price = detail.get("unit_price", 0) or 0
            quantity = detail.get("quantity", 0) or 0

            impuestos.append(
                TrasladoCreditNote(
                    tasa_cuota=str(float(iva_entity.tax_number)),
                    importe=str(float(credit_note.subtotal)),
                    base=str(float(quantity * unit_price)),
                    impuesto="002",
                    factor="Tasa",
                    codigo_multiple="TrasladoConcepto",
                )
            )

            impuestosConcept.append(
                TrasladoConcept(
                    tasa_cuota=str(float(iva_entity.tax_number)),
                    importe=str(float(credit_note.subtotal)),
                    base=str(float(quantity * unit_price)),
                    impuesto="002",
                    factor="Tasa",
                    codigo_multiple="TrasladoConcepto",
                )
            )

            if "ieps_cat_taxes_id" in detail and detail["ieps_cat_taxes_id"]:
                if ieps_amount > 0:
                    ieps_arr_details.append(ieps_amount)

                ieps_id = detail["ieps_cat_taxes_id"]
                ieps_entity = repository.get_data_by_id(CatTaxes, ieps_id)
                ieps_amount = float(detail.get("ieps_amount", 0)) or 0
                subtotal = float(credit_note.subtotal) or 0
                importe_ieps = ieps_amount * (quantity * unit_price)

                impuestos.append(
                    TrasladoCreditNote(
                        tasa_cuota=str(ieps_entity.tax_number),
                        importe=str(float(credit_note.subtotal)),
                        base=str(float(subtotal - importe_ieps)),
                        impuesto="003",
                        factor="Tasa",
                        codigo_multiple="TrasladoConcepto",
                    )
                )

                if ieps_amount > 0:
                    impuestosConcept.append(
                        TrasladoConcept(
                            tasa_cuota=str(ieps_entity.tax_number),
                            importe=str(float(credit_note.subtotal)),
                            base=str(float(subtotal - importe_ieps)),
                            impuesto="003",
                            factor="Tasa",
                            codigo_multiple="TrasladoConcepto",
                        )
                    )

            if (
                "withheld_iva_cat_taxes_id" in detail
                and detail["withheld_iva_cat_taxes_id"]
            ):
                vat_withheld_id = detail.withheld_iva_cat_taxes_id
                vat_withheld_entity = repository.get_data_by_id(
                    CatTaxes, vat_withheld_id
                )

                retencion.append(
                    RetencionCreditNote(
                        tasa_cuota=str(float(vat_withheld_entity.tax_number)),
                        importe=str(
                            float(subtotal - importe_ieps)
                            * float(detail.get("iva_amount_withheld", 0))
                        ),
                        base=str(float(quantity * unit_price)),
                        impuesto="002",
                        factor="Tasa",
                        codigo_multiple="RetencionConcepto",
                    )
                )

                retencionConcept.append(
                    retencionConcept=RetencionConcept(
                        tasa_cuota=str(float(vat_withheld_entity.tax_number)),
                        importe=str(
                            float(subtotal - importe_ieps)
                            * float(detail.iva_amount_withheld)
                        ),
                        base=str(float(quantity * unit_price)),
                        impuesto="002",
                        factor="Tasa",
                        codigo_multiple="RetencionConcepto",
                    )
                )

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

                related_cfdi.append(
                    CfdiRelacionado(
                        uuid_postmark=electronic_postmark_entity.uuid_postmark,
                        relation_type=relation_type_entity.tiporelacion_sat,
                    )
                )

        if credit_note_cfdi_relationship:
            for creditNote in credit_note_cfdi_relationship:
                relation_type_id = creditNote.get("cat_tiporelacion_sat_id")
                relation_type_entity = repository.get_data_by_id(
                    CatTiporelacionSat, relation_type_id
                )

                cfdi_id = credit_note.credit_note_id
                electronicPostmark_entity = repository.get_data_by_cfdi_id(
                    ElectronicPostmark, cfdi_id
                )

                related_cfdi.append(
                    CfdiRelacionado(
                        uuid_postmark=electronicPostmark_entity,
                        relation_type=relation_type_entity.tiporelacion_sat,
                    )
                )

        header_data = {
            "total": str(credit_note.total),
            "tipo_documento": credit_note.credit_note_id,
            "tipo_cambio": str(credit_note.exchange_rate),
            "subtotal": str(credit_note.subtotal),
            "observaciones": description,
            "moneda": moneda_entity.short_name,
            "procesoId": str(1),
            "iva": str(round(float(credit_note.iva_amount), 2)),
            "sociedad": company_entity.society,
            "ivapct": str(float(iva_entity.tax_number)),
            "forma_pago": forma_pago_entity.formapago_sat,
            "metodo_pago": metodo_pago_entity.short_name,
            "id_direccion_emision": "",
            "regimen_fiscal_emisor": regimen_fiscal_entity_company.regimenfiscal_sat,
            "lugar_expedicion": zip_code_value,
            "num_cta_pago": "",
            "ri": company_entity.ri,
            "residencia_fiscal": credit_note_fixed_data.get("country", ""),
            "id_externo": credit_note_fixed_data.get("cie_sap", ""),
            "total_traslados": str(round(float(credit_note.iva_amount), 2)),
            "total_retenidos": str(round(float(iva_amount_withheld), 2)),
            "incluir_domicilio_pdf": "",
            "cfdiTipoRelacion": regimen_fiscal.name,
            "fixed_data": client,
            "translado": impuestos,
            "retencion": retencion,
            "related_cfdi": related_cfdi,
        }

        if generalPublic is not None:
            header_data["data_general_data"] = generalPublic

        header = HeaderCreditNote(**header_data)

        body = BodyCreditNote(
            objeto_impuesto="",
            comentario=credit_note.comments,
            cuenta_predial="",
            cantidad=str(float(quantity)),
            concepto=description,
            importe=str(float(unit_price) * float(quantity)),
            descripcion=description,
            precio_unitario=str(float(unit_price)),
            unidad_medida_m_u=clave_unidad_entity.description,
            producto_servicio=producto_servicio_entity.descripcion,
            unidad_medida=clave_unidad_entity.description,
            renglon=str(1),
            traslado=impuestosConcept,
            retencion=retencionConcept,
        )

        data_electronic_postmark, electronic_next_val = (
            generate_electronic_postmark_data(
                credit_note.credit_note_id, DocumentTypes.NOTA_CREDITO.value, repository
            )
        )

        electronic_postmark = ElectronicPostmark(
            electronic_postmark_id=data_electronic_postmark["electronic_postmark_id"],
            cfdi_id=data_electronic_postmark["cfdi_id"],
            postmark_backup_id=data_electronic_postmark["postmark_backup_id"],
            tracking_folio=data_electronic_postmark["tracking_folio"],
            cat_document_type_id=data_electronic_postmark["cat_document_type_id"],
        )

        repository.insert(electronic_postmark)

        electronic_postmark_transfer = ElectronicPostmarkSend(
            cfdi_id=data_electronic_postmark["cfdi_id"],
            electronic_postmark_id=data_electronic_postmark["electronic_postmark_id"],
            tracking_folio=data_electronic_postmark["tracking_folio"],
        )

        final_result = {
            "electronic_postmark": electronic_postmark_transfer,
            "header": header,
            "body": [body],
        }

        xml_set = XmlSetCreditNote(**final_result)
        print("------------------------")
        print(deep_type_to_string(xml_set.model_dump()))
        logger.info(f"{deep_type_to_string(xml_set.model_dump())}")

        print("------------------------")

        DOMAIN_EVENTS["billing-collect.credit-note.create.in"][0]["data"] = (
            deep_type_to_string(xml_set.model_dump())
        )
        return electronic_next_val

    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.filter-credit-note.in")
def search_credit_note(data, context):
    try:
        with SessionManager() as session_manager:
            credit_note_repository = CreditNoteRepository(session_manager)
            match (data.get("action_type")):
                case ActionTypes.CREDIT_NOTES_SEARCH.value:
                    filter = FilterCreditNotes(**data["filter_credit_notes"])
                    results = credit_note_repository.credit_note_search(filter)

                case ActionTypes.CFDI_RELATIONSHIP_SEARCH.value:
                    filter = FilterBilling(**data["filter_billing"])
                    is_filtered_search = True
                    results = credit_note_repository.credit_note_cfdi_search(
                        filter, is_filtered_search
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
            results = deep_type_to_string(results)

            return Ok(results)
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
