import logging
from result import Ok, Err
from sqlmodel import select
from application.events_manager import DOMAIN_EVENTS
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.companies.company import Company
from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.invoice.invoices import Invoices
from domain.entities.multi_pac.xml_set_credit_notes import (
    BodyCreditNote,
    HeaderCreditNote,
    ImpuestosCreditNote,
    TrasladoCreditNote,
    XmlSetCreditNote,
    Domicilio,
    Client,
    Emisor,
    Traslado,
    CfdiRelacionado,
)
from domain.repositories.general_public.general_public import GeneralPublicRepository
from domain.repositories.invoice.invoice_repository import (
    InvoiceBalanceRepository,
    InvoiceRepository,
)
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.replace_to_str import replace_to_str
from domain.utils.response_message import OkMessage
from domain.utils.status_enums import Facturas, NotasDeCredito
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
            )

            create_data_set_send(
                credit_note,
                data.get("credit_note_details"),
                data.get("credit_note_fixed_data"),
            )

            return Ok(OkMessage.SUCCESSFUL_OPERATION.value)
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)


def create_data_set_send(credit_note, credit_note_details, credit_note_fixed_data):
    try:
        regimen_fiscal_id = credit_note_fixed_data.get("cat_regimenfiscal_sat_id")
        regimen_fiscal_entity = session_manager.session.get(
            CatRegimenfiscalSat, regimen_fiscal_id
        )

        moneda_id = credit_note_fixed_data.get("moneda_sat_id")
        moneda_entity = session_manager.session.get(CatMonedaSat, moneda_id)

        iva_id = credit_note.get("iva_cat_taxes_id")
        iva_entity = session_manager.session.get(CatTaxes, iva_id)

        forma_pago_id = credit_note.get("cat_formapago_sat_id")
        forma_pago_entity = session_manager.session.get(CatFormaPagoSat, forma_pago_id)

        metodo_pago_id = credit_note.get("cat_metodopago_sat_id")
        metodo_pago_entity = session_manager.session.get(
            CatMetodoPagoSat, metodo_pago_id
        )

        clave_unidad_id = credit_note.get("cat_claveunidad_sat_id")
        clave_unidad_entity = session_manager.session.get(
            CatClaveunidadSat, clave_unidad_id
        )

        producto_servicio_id = credit_note.get("cat_claveunidad_sat_id")
        producto_servicio_entity = session_manager.session.get(
            CatClaveunidadSat, producto_servicio_id
        )

        company_ids = credit_note.get("company_id")
        company_entity = session_manager.session.get(Company, company_ids)
        regimen_fiscal_id_company = company_entity.regimen_fiscal_id
        regimen_fiscal_entity_company = session_manager.session.get(
            CatRegimenfiscalSat, regimen_fiscal_id_company
        )

        header = HeaderCreditNote(
            total=str(credit_note.total),
            tipoDocumento=credit_note.credit_note_id,
            tipo_cambio=str(credit_note.exchange_rate),
            subtotal=str(credit_note.subtotal),
            observaciones=credit_note_details.description,
            moneda=moneda_entity.short_name,
            procesoId=str(1),
            iva=str(round(float(credit_note.iva_amount), 2)),
            sociedad=company_entity.society,
            ivapct=str(float(iva_entity.tax_number)),
            cfdiTipoRelacion=regimen_fiscal_entity.description,
            totaldeTrasladosImpLoc=str(round(float(credit_note.iva_amount), 2)),
            totaldeRetencionesImpLoc=str(
                round(float(credit_note_details.iva_amount_withheld), 2)
            ),
            cfdiFormaPago=forma_pago_entity.name,
            cfdiMetodoPago=metodo_pago_entity.name,
            id_direccion_emision="",
            regimen_fiscal_emisor=regimen_fiscal_entity_company.name,
            lugar_expedicion=credit_note_fixed_data.zip_code or "",
            num_cta_pago="",
            impuestos=ImpuestosCreditNote(
                totalImpuestosTrasladados=str(round(float(credit_note.iva_amount), 2)),
                codigoMultiple="TrasladoConcepto",
                traslado=[
                    TrasladoCreditNote(
                        cfdiImporte=str(
                            float(credit_note_details.unit_price)
                            * float(credit_note_details.unit_price)
                        ),
                        cfdiBase="",
                        cfdiTasaOCuota="",
                        CodigoMultiple="TrasladoConcepto",
                        cfdiImpuesto="",
                    )
                ],
            ),
        )

        client = Client(
            name=credit_note_fixed_data.name,
            short_name=credit_note_fixed_data.short_name,
            rfc=credit_note_fixed_data.rfc,
            email="",
            idExterior="",
            usocfdi_sat=credit_note_fixed_data.usocfdi_sat,
            domicilio=Domicilio(
                colonia=credit_note_fixed_data.locality,
                codigo_postal=credit_note_fixed_data.zip_code,
                calle=credit_note_fixed_data.street,
                numero_exterior=credit_note_fixed_data.outdoor_number,
                numero_interior=credit_note_fixed_data.indoor_number,
                pais=credit_note_fixed_data.country,
                estado=credit_note_fixed_data.state,
                localidad=credit_note_fixed_data.locality,
                municipio=credit_note_fixed_data.borough,
            ),
        )

        emisor = Emisor(RI=company_entity.ri)

        body = BodyCreditNote(
            comentario=credit_note.comments,
            descripcion=credit_note_details.description,
            cfdiClaveUnidad=clave_unidad_entity.description,
            cfdiClaveProdServ=producto_servicio_entity.descripcion,
            u_x0020_de_x0020_M=clave_unidad_entity.description,
            renglon=str(1),
            precio_unitario=credit_note_details.unit_price,
            cantidad=credit_note_details.quantity,
            concepto=credit_note_details.description,
            importe=str(
                float(credit_note_details.unit_price)
                * float(credit_note_details.unit_price)
            ),
            traslado=[
                Traslado(
                    cfdiTipoFactor="Tasa",
                    cfdiImpuesto="",
                    cfdiBase="",
                    cfdiImporte="",
                    cfdiTasaOCuota="",
                    codigoMultiple="TrasladoConcepto",
                )
            ],
        )

        cfdi_relacionado = CfdiRelacionado(
            cfdiUUID="", codigoMultiple="TrasladoConcepto"
        )

        final_result = {
            "header": header,
            "client": client,
            "emisor": emisor,
            "body": body,
            "cfdiRelacionado": cfdi_relacionado,
        }

        xml_set = XmlSetCreditNote(**final_result)
        print("------------------------")
        print(deep_type_to_string(xml_set.model_dump()))
        logger.info(f"{deep_type_to_string(xml_set.model_dump())}")

        print("------------------------")

        DOMAIN_EVENTS["billing-collect.credit-note.create.in"][0]["data"] = (
            deep_type_to_string(xml_set.model_dump())
        )

    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return Err(f"Unexpected error: {str(e)}")


def create_data_set_send(credit_note, credit_note_details, credit_note_fixed_data):
    try:
        regimen_fiscal_id = credit_note_fixed_data.get("cat_regimenfiscal_sat_id")
        regimen_fiscal_entity = session_manager.session.get(
            CatRegimenfiscalSat, regimen_fiscal_id
        )

        moneda_id = credit_note_fixed_data.get("moneda_sat_id")
        moneda_entity = session_manager.session.get(CatMonedaSat, moneda_id)

        iva_id = credit_note.get("iva_cat_taxes_id")
        iva_entity = session_manager.session.get(CatTaxes, iva_id)

        forma_pago_id = credit_note.get("cat_formapago_sat_id")
        forma_pago_entity = session_manager.session.get(CatFormaPagoSat, forma_pago_id)

        metodo_pago_id = credit_note.get("cat_metodopago_sat_id")
        metodo_pago_entity = session_manager.session.get(
            CatMetodoPagoSat, metodo_pago_id
        )

        clave_unidad_id = credit_note.get("cat_claveunidad_sat_id")
        clave_unidad_entity = session_manager.session.get(
            CatClaveunidadSat, clave_unidad_id
        )

        producto_servicio_id = credit_note.get("cat_claveunidad_sat_id")
        producto_servicio_entity = session_manager.session.get(
            CatClaveunidadSat, producto_servicio_id
        )

        company_ids = credit_note.get("company_id")
        company_entity = session_manager.session.get(Company, company_ids)
        regimen_fiscal_id_company = company_entity.regimen_fiscal_id
        regimen_fiscal_entity_company = session_manager.session.get(
            CatRegimenfiscalSat, regimen_fiscal_id_company
        )

        header = HeaderCreditNote(
            total=str(credit_note.total),
            tipoDocumento=credit_note.credit_note_id,
            tipo_cambio=str(credit_note.exchange_rate),
            subtotal=str(credit_note.subtotal),
            observaciones=credit_note_details.description,
            moneda=moneda_entity.short_name,
            procesoId=str(1),
            iva=str(round(float(credit_note.iva_amount), 2)),
            sociedad=company_entity.society,
            ivapct=str(float(iva_entity.tax_number)),
            cfdiTipoRelacion=regimen_fiscal_entity.description,
            totaldeTrasladosImpLoc=str(round(float(credit_note.iva_amount), 2)),
            totaldeRetencionesImpLoc=str(
                round(float(credit_note_details.iva_amount_withheld), 2)
            ),
            cfdiFormaPago=forma_pago_entity.name,
            cfdiMetodoPago=metodo_pago_entity.name,
            id_direccion_emision="",
            regimen_fiscal_emisor=regimen_fiscal_entity_company.name,
            lugar_expedicion=credit_note_fixed_data.zip_code or "",
            num_cta_pago="",
            impuestos=ImpuestosCreditNote(
                totalImpuestosTrasladados=str(round(float(credit_note.iva_amount), 2)),
                codigoMultiple="TrasladoConcepto",
                traslado=[
                    TrasladoCreditNote(
                        cfdiImporte=str(
                            float(credit_note_details.unit_price)
                            * float(credit_note_details.unit_price)
                        ),
                        cfdiBase="",
                        cfdiTasaOCuota="",
                        CodigoMultiple="TrasladoConcepto",
                        cfdiImpuesto="",
                    )
                ],
            ),
        )

        client = Client(
            name=credit_note_fixed_data.name,
            short_name=credit_note_fixed_data.short_name,
            rfc=credit_note_fixed_data.rfc,
            email="",
            idExterior="",
            usocfdi_sat=credit_note_fixed_data.usocfdi_sat,
            domicilio=Domicilio(
                colonia=credit_note_fixed_data.locality,
                codigo_postal=credit_note_fixed_data.zip_code,
                calle=credit_note_fixed_data.street,
                numero_exterior=credit_note_fixed_data.outdoor_number,
                numero_interior=credit_note_fixed_data.indoor_number,
                pais=credit_note_fixed_data.country,
                estado=credit_note_fixed_data.state,
                localidad=credit_note_fixed_data.locality,
                municipio=credit_note_fixed_data.borough,
            ),
        )

        emisor = Emisor(RI=company_entity.ri)

        body = BodyCreditNote(
            comentario=credit_note.comments,
            descripcion=credit_note_details.description,
            cfdiClaveUnidad=clave_unidad_entity.description,
            cfdiClaveProdServ=producto_servicio_entity.descripcion,
            u_x0020_de_x0020_M=clave_unidad_entity.description,
            renglon=str(1),
            precio_unitario=credit_note_details.unit_price,
            cantidad=credit_note_details.quantity,
            concepto=credit_note_details.description,
            importe=str(
                float(credit_note_details.unit_price)
                * float(credit_note_details.unit_price)
            ),
            traslado=[
                Traslado(
                    cfdiTipoFactor="Tasa",
                    cfdiImpuesto="",
                    cfdiBase="",
                    cfdiImporte="",
                    cfdiTasaOCuota="",
                    codigoMultiple="TrasladoConcepto",
                )
            ],
        )

        cfdi_relacionado = CfdiRelacionado(
            cfdiUUID="", codigoMultiple="TrasladoConcepto"
        )

        final_result = {
            "header": header,
            "client": client,
            "emisor": emisor,
            "body": body,
            "cfdiRelacionado": cfdi_relacionado,
        }

        xml_set = XmlSetCreditNote(**final_result)
        print("------------------------")
        print(deep_type_to_string(xml_set.model_dump()))
        logger.info(f"{deep_type_to_string(xml_set.model_dump())}")

        print("------------------------")

        DOMAIN_EVENTS["billing-collect.credit-note.create.in"][0]["data"] = (
            deep_type_to_string(xml_set.model_dump())
        )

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
