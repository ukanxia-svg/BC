import logging
from result import Ok, Err
from sqlmodel import select
from decimal import ROUND_DOWN, ROUND_FLOOR, ROUND_HALF_UP, Decimal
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
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_tiporelacion_sat import CatTiporelacionSat
from domain.entities.companies.company import Company
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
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
from domain.utils.replace_to_str import replace_none, replace_to_str
from domain.utils.response_message import OkMessage
from domain.utils.rounder import round_up, round_up_totals, safe_decimal
from domain.utils.status_enums import DocumentTypes, Facturas, NotasDeCredito
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.entities.filter import FilterBillingCreditNotes, FilterCreditNotes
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
            electronic_postmark_repository = ElectronicPostmarkRepository(
                session_manager
            )
            subsidiary_repository = SubsidiariesRepository(CreditNote, session_manager)
            credit_note = CreditNote(**data)
            invoice_outer_repository = CatInvoicesOuterIdRepository(session_manager)
            
            credit_note_fixed_data = data.get("credit_note_fixed_data")
            if (
                not credit_note_fixed_data or
                not credit_note_fixed_data.get("cat_regimenfiscal_sat_id") or
                not credit_note_fixed_data.get("rfc") or
                not credit_note_fixed_data.get("usocfdi_sat") or
                not credit_note_fixed_data.get("zip_code")
            ):
                return Err(ErrorCode.UNEXPECTED_ERROR.value)
            
            if data.get("credit_note_details"):
                for detail in data["credit_note_details"]:
                    if all(
                        detail.get(field) is not None
                        for field in [
                            "unit_price",
                            "quantity",
                            "subtotal",
                            "iva_amount",
                            "total"
                        ]
                    ):
                        iva_id = credit_note.iva_cat_taxes_id
                        iva_entity = repository.get_data_by_id(CatTaxes, iva_id)
                        
                        detail["subtotal"] = round(detail["total"] / (1 + iva_entity.tax_number), 2)
                        data["subtotal"] = round(float(data["subtotal"]) + detail["subtotal"], 2)

                        detail["iva_amount"] = round(detail["subtotal"] * iva_entity.tax_number, 2)
                        data["iva_amount"] = round(data["iva_amount"] + detail["iva_amount"], 2)
                        
                        data["ieps_amount"] = float(data.get("ieps_amount", 0))
                        ieps_amount = float(detail.get("ieps_amount", 0))
                        detail["ieps_amount"] = round(ieps_amount, 2)
                        data["ieps_amount"] += round(detail["ieps_amount"], 2)
                        
                        data["iva_amount_withheld"] = float(data.get("iva_amount_withheld", 0))
                        iva_amount_withheld = float(detail.get("iva_amount_withheld", 0))
                        detail["iva_amount_withheld"] = round(iva_amount_withheld, 2)
                        data["iva_amount_withheld"] += round(detail["iva_amount_withheld"], 2)
                        
                        data["amount_retained"] = data.get("amount_retained", 0.0)
                        discount = float(detail.get("discount", 0)) 
                        if discount > 0:
                            detail["discount"] = round(detail["subtotal"] * (discount / 100), 2)
                        else:
                            detail["discount"] = 0
                        data["amount_retained"] = round(data["amount_retained"] + detail["discount"], 2)

                        if data["amount_retained"] > 0:
                            data["total"] = round(data.get("total", 0) + detail["total"] - data["amount_retained"], 2)
                        else:
                            data["total"] = round(data.get("total", 0) + detail["total"], 2)

                        credit_note_detail_repository = CreditNoteDetailRepository(
                            session_manager
                        )
                        credit_note_detail = CreditNoteDetail(**detail)
                        credit_note_detail.created_by = email
                        credit_note_detail.updated_by = email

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
                            invoice_outer_repository
                        )
                        
                        if isinstance(tracking, (int, float)):
                            credit_note.created_by = email
                            credit_note.updated_by = email
                            credit_note.subtotal = Decimal(credit_note.subtotal)
                            credit_note_repository.credit_note_add(credit_note)
                            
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
                                            continue

                                        balance, total = invoice_balance
                                        total = Decimal(total)
                                        if balance is None or balance <= 0:
                                            selected_invoice.object_status_id = Facturas.PAGADA.value
                                        elif balance == invoice_data.get("subtotal_related"):
                                            selected_invoice.object_status_id = Facturas.PAGADA.value
                                        elif invoice_data.get("total_related") == balance:
                                            selected_invoice.object_status_id = (
                                                Facturas.PENDIENTE_DE_PAGO.value
                                            )
                                        elif invoice_data.get("total_related") < total:
                                            selected_invoice.object_status_id = (
                                                Facturas.PAGADA_PARCIALMENTE.value
                                            )
                                        session_manager.session.add(selected_invoice)
                                        session_manager.session.commit()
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
                                credit_note.object_status_id = NotasDeCredito.POR_APLICAR.value
                                session_manager.session.add(credit_note)
                
                            return Ok(f"{OkMessage.CREDIT_NOTE_SUCCESS.value}: {str(tracking)}")
                        else:
                            return Err(f"{ErrorCode.UNEXPECTED_ERROR.value}: {str(tracking)}")
                        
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
    electronic_postmark_repository,
    subsidiary_repository,
    invoice_outer_repository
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

        description = None
        iva_amount_withheld = None
        impuestos = []
        related_cfdi = []
        importe_ieps = 0.0
        retencion = []
        generalPublic = {}
        renglon = 1
        body_set = []
        ieps_arr_details = []
        ieps_to_head = False
        whitheld_to_head = False
        decimales = Decimal("0.01")

        if credit_note_general_public is not None and credit_note_general_public.get(
            "general_public_id"
        ):
            meses_id = credit_note_general_public.get("cat_meses_sat_id")
            meses_entity = repository.get_data_by_id(CatMesesSat, meses_id)

            perioricidad_id = credit_note_general_public.get("cat_periodicidad_sat_id")
            perioricidad_entity = repository.get_data_by_id(
                CatPeriodicidadSat, perioricidad_id
            )

            generalPublic = DataGeneralCreditNotes(
                meses=meses_entity.short_name,
                perioricidad=perioricidad_entity.periodicidad_sat,
                year=credit_note_general_public.get("year"),
            )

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
        client = FixedDataCreditNote(**client_fixed_data)
        
        for detail in credit_note_details:
            body = {}
            traslado_ieps_body = {}
            traslado_concepto_body_set = []
            retencion_body = RetencionCreditNote()
            description = detail.get("description")
            
            clave_unidad_id = detail["cat_claveunidad_sat_id"]
            producto_servicio_id = detail["cat_producto_servicio_id"]

            clave_unidad_entity = repository.get_data_by_id(
                CatClaveunidadSat, clave_unidad_id
            )
            producto_servicio_entity = repository.get_data_by_id(
                CatProductosServiciosSat, producto_servicio_id
            )
            
            traslado_concepto_body_set.append(TrasladoCreditNote(
                tasa_cuota=str(iva_entity.tax_number),
                base=str((Decimal(detail.get("subtotal", 0)) * Decimal(detail.get("quantity", 0))).quantize(decimales, rounding=ROUND_HALF_UP)),
                importe=f'{Decimal(detail.get("iva_amount")):.2f}',
                factor="Tasa",
                impuesto="002",
                codigo_multiple="TrasladoConcepto",
            ))

            if "ieps_cat_taxes_id" in detail and detail["ieps_cat_taxes_id"]:
                ieps_id = detail["ieps_cat_taxes_id"]
                ieps_entity = repository.get_data_by_id(CatTaxes, ieps_id)
                ieps_amount = Decimal(detail.get("ieps_amount", 0))
                # subtotal = Decimal(credit_note.subtotal)
                
                if ieps_amount > 0:
                    ieps_arr_details.append(ieps_amount)
                    importe_ieps = round_up(Decimal(float(detail.get("quantity")) * float(detail.get("subtotal")) * float(ieps_amount)), decimals=2)
                    base_ieps_detail = round_up(Decimal(float(detail.get("quantity")) * float(detail.get("subtotal"))), decimals=2)
                    
                    traslado_ieps_body = TrasladoCreditNote(
                        tasa_cuota=str(round_up(ieps_amount, decimals=2)),
                        base=str(base_ieps_detail),
                        importe=str(importe_ieps),
                        factor="Tasa",
                        impuesto="003",
                        codigo_multiple="TrasladoConcepto"
                    )
                    
                    ieps_to_head = True
                    traslado_concepto_body_set.append(traslado_ieps_body)


            if "withheld_iva_cat_taxes_id" in detail and detail["withheld_iva_cat_taxes_id"]:
                vat_withheld_id = detail["withheld_iva_cat_taxes_id"]
                vat_withheld_entity = repository.get_data_by_id(CatTaxes, vat_withheld_id)
                vat_withheld_amount = Decimal(detail.get("iva_amount_withheld", 0))
                
                retencion_body = RetencionCreditNote(
                    tasa_cuota=str(round(vat_withheld_amount, decimals=0.01)),
                    base=str(round(float(detail.get("quantity")) * float(detail.get("subtotal")) - float(importe_ieps), decimals=0.01)),
                    codigo_multiple="RetencionConcepto",
                    factor="Tasa",
                    impuesto="002"
                )
                whitheld_to_head = True
                body.retencion.append(retencion_body)
            
            body = BodyCreditNote(
                objeto_impuesto=iva_entity.objeto_impuesto,
                comentario=description,
                cuenta_predial="",
                cantidad = f"{Decimal(detail.get('quantity')):.2f}",
                concepto=description,
                importe=str((Decimal(detail.get("subtotal", 0)) * Decimal(detail.get("quantity", 0))).quantize(decimales, rounding=ROUND_HALF_UP)),
                descripcion=description,
                precio_unitario=str(Decimal(detail.get("subtotal", 0)).quantize(decimales, rounding=ROUND_HALF_UP)),
                unidad_medida_m_u=clave_unidad_entity.description,
                producto_servicio=producto_servicio_entity.cat_producto_servicio,
                unidad_medida=clave_unidad_entity.claveunidad_sat,
                renglon=str(renglon),
                traslado=traslado_concepto_body_set,
                retencion=retencion,
            )
             
            renglon += 1
            body_set.append(body)
        
        traslado_header_set = TrasladoCreditNote(
            tasa_cuota=str(iva_entity.tax_number),
            base = str(
                round_up_totals(
                    safe_decimal(credit_note.subtotal) +
                    safe_decimal(credit_note.ieps_amount) -
                    safe_decimal(credit_note.amount_retained)
                )
            ),
            importe=str(round_up_totals(safe_decimal(credit_note.iva_amount))),
            factor="Tasa",
            impuesto="002",
            codigo_multiple="TrasladoConcepto"
        )
        impuestos.append(traslado_header_set)

        if ieps_to_head:
            ieps_arr_details = list(set(ieps_arr_details))
            for traslado_ieps in ieps_arr_details:
                traslado_header_set = TrasladoCreditNote(
                    tasa_cuota=str(traslado_ieps),
                    base=str(credit_note.subtotal),
                    importe=str(round(float(credit_note.iva_amount), decimals=0.01)),
                    factor="Tasa",
                    impuesto="003",
                    codigo_multiple="TrasladoConcepto",
                )
                impuestos.append(traslado_header_set)

        if whitheld_to_head:
            retencion_arr_details = list(set(retencion_arr_details))
            for retencion_whitheld in retencion_arr_details:
                retencion_header_set = TrasladoCreditNote(
                    tasa_cuota=str(retencion_whitheld),
                    base=str(credit_note.subtotal),
                    importe=str(round(float(credit_note.iva_amount_withheld), decimals=0.01)),
                    factor="Tasa",
                    impuesto="002",
                    codigo_multiple="TrasladoConcepto",
                )
                retencion.append(retencion_header_set)
    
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
            for creditNote in credit_note_cfdi_relationship:
                relation_type_id = creditNote.get("cat_tiporelacion_sat_id")
                relation_type_entity = repository.get_data_by_id(
                    CatTiporelacionSat, relation_type_id
                )
                cfdi_id = credit_note.credit_note_id
                electronicPostmark_entity = repository.get_data_by_cfdi_id(
                    ElectronicPostmark, cfdi_id
                )
                
                if not electronic_postmark_entity or not electronic_postmark_entity.uuid_postmark:
                    return Err(ErrorCode.MISSING_UUID_POSTMARK.value)

                related_cfdi.append(
                    CfdiRelacionado(
                        uuid_postmark=electronicPostmark_entity,
                        relation_type=relation_type_entity.tiporelacion_sat,
                    )
                )

        serie_id = credit_note.cat_serie_id
        serie_entity = repository.get_data_by_id(CatSeries, serie_id)
        
        header_data = {
            "total": f"{Decimal(credit_note.total):.2f}",
            "tipo_cambio": str(credit_note.exchange_rate),
            "subtotal": f"{Decimal(credit_note.subtotal):.2f}",
            "observaciones": description,
            "moneda": moneda_entity.short_name,
            "procesoId": str(1),
            "iva": f"{Decimal(credit_note.iva_amount):.2f}",
            "ivapct": str(int(iva_entity.tax_percentage)),
            "forma_pago": forma_pago_entity.formapago_sat if forma_pago_entity else "",
            "metodo_pago": metodo_pago_entity.short_name,
            "id_direccion_emision": str(serie_entity.sender_address_id),
            "serie": serie_entity.short_name,
            "regimen_fiscal_emisor": regimen_fiscal_entity_company.regimenfiscal_sat,
            "domicilio_fiscal_receptor":replace_none(get_zipcode(subsidiary_repository,
                                                               credit_note_fixed_data.get("rfc"), company_ids,
                                                               credit_note.company_id,
                                                               credit_note.subsidiary_id,
                                                               credit_note_fixed_data.get("zip_code"))),
            "lugar_expedicion": company_entity.zip_code,
            "num_cta_pago": "",
            "ri": company_entity.ri,
            "id_externo": replace_none(invoice_outer_repository.get_invoice_outer_value(credit_note.company_id,
                                                                                        credit_note_fixed_data.get("customer_id"),
                                                                                        credit_note_fixed_data.get("cie_sap"))),
            "total_traslados": f"{float(credit_note.iva_amount):.2f}",
            "total_retenidos": f"{float(iva_amount_withheld or 0):.2f}",
            "incluir_domicilio_pdf": "",
            "cfdiTipoRelacion": '',
            "fixed_data": client,
            "traslado": impuestos,
            "retencion": retencion,
            "related_cfdi": related_cfdi,
            "data_general_data": generalPublic,
        }

        header = HeaderCreditNote(**header_data)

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

        final_result = {
            "electronic_postmark": electronic_postmark_transfer,
            "header": header,
            "body": body_set,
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


@register_action("billing-collect.credit-note.search.in")
def search_credit_note(data, context):
    try:
        page = data.get("page", 1)
        page_size = data.get("page_size", 15)

        with SessionManager() as session_manager:
            credit_note_repository = CreditNoteRepository(session_manager)
            match (data.get("action_type")):
                case ActionTypes.CREDIT_NOTES_SEARCH.value:
                    filter = FilterCreditNotes(**data["filter_credit_notes"])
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
        logger.error(e)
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
