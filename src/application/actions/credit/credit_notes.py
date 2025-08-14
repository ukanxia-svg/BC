import logging
from result import Ok, Err
from uuid_extensions import uuid7
from domain.entities.invoice.other_income import OtherIncomeInvoice, OtherIncomesDetails
from domain.repositories.Contract.contract import ContractRepository
from sqlmodel import select
from decimal import ROUND_HALF_UP, Decimal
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
from domain.utils.replace_to_str import replace_none, replace_to_str
from domain.utils.response_message import OkMessage
from domain.utils.rounder import round_up, round_up_totals, safe_decimal, to_decimal_with_two_places
from domain.utils.status_enums import CatInvoiceTypes, DocumentTypes, Facturas, FlatFee, Generico, NotasDeCredito, Subjects, Taxes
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
            domain_events = []
            credit_note_repository = CreditNoteRepository(session_manager)
            repository = BaseRepository(model=None, session=session_manager.session)
            electronic_postmark_repository = ElectronicPostmarkRepository(
                session_manager
            )
            subsidiary_repository = SubsidiariesRepository(CreditNote, session_manager)
            credit_note = CreditNote(**data)
            invoice_outer_repository = CatInvoicesOuterIdRepository(session_manager)
            contract_repository = ContractRepository(session_manager=session_manager)
            
            credit_note_fixed_data = data.get("credit_note_fixed_data")
            if (
                not credit_note_fixed_data or
                not credit_note_fixed_data.get("cat_regimenfiscal_sat_id") or
                not credit_note_fixed_data.get("rfc") or
                not credit_note_fixed_data.get("usocfdi_sat") or
                not credit_note_fixed_data.get("zip_code")
            ):
                return Err(f"{ErrorCode.UNEXPECTED_ERROR.value}:  {e}")
            
            if data.get("credit_note_details"):
                for detail in data["credit_note_details"]:
                    if all(
                        detail.get(field) is not None
                        for field in [
                            "unit_price",
                            "quantity",
                            "subtotal",
                            "total"
                        ]
                    ):
                        data["iva_amount"] = Decimal(data.get("iva_amount", 0))
                        data["ieps_amount"] = Decimal(data.get("ieps_amount", 0))
                        data["iva_amount_withheld"] = Decimal(data.get("iva_amount_withheld", 0))
                        data["subtotal"] = Decimal(data.get("subtotal", 0))
                        data["total"] = Decimal(data.get("total", 0))
                        
                        detail["subtotal"] = round(Decimal(detail.get("subtotal", 0)), 2)
                        data["subtotal"] += round(Decimal(detail["subtotal"]), 2)
                        subtotal = Decimal(detail["subtotal"])
                        invoice_id= None
                        
                        ieps_id = detail.get("ieps_cat_taxes_id", "")
                        ieps_amount = 0
                        if ieps_id:
                            ieps_entity = repository.get_data_by_id(CatTaxes, ieps_id)
                            rate = Decimal(ieps_entity.tax_number).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP) 
                            ieps_amount = subtotal * rate  
                            ieps_amount = ieps_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                            detail["ieps_amount"] = ieps_amount
                            data["ieps_amount"] += ieps_amount
                        
                        iva_id = credit_note.iva_cat_taxes_id
                        iva_entity = repository.get_data_by_id(CatTaxes, iva_id)
                        detail["iva_amount"] = 0
                        base_iva = round(Decimal(detail.get("subtotal", 0)) + Decimal(detail["ieps_amount"]), 2)
                        iva_percentage = Decimal(iva_entity.tax_number)
                        iva_amount = round(base_iva * iva_percentage, 2)
                        detail["iva_amount"] = iva_amount
                        data["iva_amount"] += iva_amount

                        iva_withheld_id = detail.get("withheld_iva_cat_taxes_id", "")
                        iva_amount_withheld = 0
                        if iva_withheld_id:
                            iva_withheld_entity = repository.get_data_by_id(CatTaxes, iva_withheld_id)
                            rate = Decimal(iva_withheld_entity.tax_number).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP) 
                            iva_amount_withheld = subtotal * rate  
                            iva_amount_withheld = iva_amount_withheld.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                            detail["iva_amount_withheld"] = iva_amount_withheld
                            data["iva_amount_withheld"] += iva_amount_withheld
                        

                        detail["total"] = round(
                            Decimal(detail["subtotal"] or 0) +
                            Decimal(detail["ieps_amount"] or 0) +
                            Decimal(detail["iva_amount"] or 0) -
                            Decimal(iva_amount_withheld or 0),
                            2
                        )
                        data["total"] += Decimal(detail["total"])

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
                            invoice_outer_repository,
                            domain_events
                        )
                        
                        if isinstance(tracking, (int, Decimal)):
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
                                    credit_notes_invoice = credit_note_invoice_repository.invoice_be_paid_only_with_credit_notes(invoice_id)

                                    ffir = select(FlatFeeInvoices).where(FlatFeeInvoices.invoice_id == invoice_id)
                                    flat_fee_invoice_relation = session_manager.session.exec(ffir).first()
                                    flat_fee_data = session_manager.session.get(FlatFees, flat_fee_invoice_relation.flat_fee_id)

                                    oii = select(OtherIncomeInvoice).where(OtherIncomeInvoice.invoice_id == invoice_id)
                                    other_income_invoice_relation = session_manager.session.exec(oii).first()
                                    other_incomes_details_data = session_manager.session.get(OtherIncomesDetails, other_income_invoice_relation.other_income_detail_id)

                                    invoiceRepository = InvoiceRepository(Invoices, session_manager.session)
                                    invoice_type = invoiceRepository.get_invoice_types(invoice_id)
                                    type_invoice = invoice_type[0] if invoice_type else None
                                    
                                    if selected_invoice:
                                        invoice_balance = InvoiceBalanceRepository(
                                            SessionManager().session
                                        ).calc_invoice_balance(invoice_id)

                                        if invoice_balance is None:
                                            continue
                                        balance, total = invoice_balance
                                        balance = to_decimal_with_two_places(balance) if balance is not None else Decimal("0.00")
                                        total = to_decimal_with_two_places(total)
                                        total_related = to_decimal_with_two_places(invoice_data.get("total_related", "0"))
                                        subtotal_related = to_decimal_with_two_places(invoice_data.get("subtotal_related", "0"))
                                        
                                        invoice_balance = Decimal(selected_invoice.balance or 0.00)
                                        invoice_balance_column = invoice_balance - Decimal(total_related)
                                        selected_invoice.balance = invoice_balance_column
                                        logger.debug(f"Create Credit note: invoice balance: {balance}")
                                        logger.info(f'cubierto con notas de crédito es: {credit_notes_invoice}')
                                        logger.info(f'subtotal de la factura es: {selected_invoice.subtotal}')
                                        if balance <= 0:
                                            selected_invoice.object_status_id = Facturas.PAGADA.value
                                            if selected_invoice.subtotal == credit_notes_invoice:
                                                flat_fee_invoice_relation.object_status_id = Generico.INACTIVO.value
                                                flat_fee_data.object_status_id = FlatFee.ACTIVO.value
                                                session_manager.session.add(flat_fee_invoice_relation)
                                                session_manager.session.add(flat_fee_data)
                                            
                                            if type_invoice == CatInvoiceTypes.OTROS_INGRESOS.value:
                                                other_income_invoice_relation.object_status_id = Generico.INACTIVO.value
                                                other_incomes_details_data.is_invoiced = False
                                                session_manager.session.add(other_income_invoice_relation)
                                                session_manager.session.add(other_incomes_details_data)
                                                
                                        elif balance == subtotal_related:
                                            selected_invoice.object_status_id = Facturas.PAGADA.value
                                            if selected_invoice.subtotal == credit_notes_invoice:
                                                flat_fee_invoice_relation.object_status_id = Generico.INACTIVO.value
                                                flat_fee_data.object_status_id = FlatFee.ACTIVO.value
                                                session_manager.session.add(flat_fee_invoice_relation)
                                                session_manager.session.add(flat_fee_data)
                                            
                                            if type_invoice == CatInvoiceTypes.OTROS_INGRESOS.value:
                                                other_income_invoice_relation.object_status_id = Generico.INACTIVO.value
                                                other_incomes_details_data.is_invoiced = False
                                                session_manager.session.add(other_income_invoice_relation)
                                                session_manager.session.add(other_incomes_details_data)
                                                
                                        elif balance == total_related:
                                            selected_invoice.object_status_id = Facturas.PENDIENTE_DE_PAGO.value
                                        elif total_related < total:
                                            selected_invoice.object_status_id = Facturas.PAGADA_PARCIALMENTE.value
                                        session_manager.session.add(selected_invoice)
                                        session_manager.session.commit()
                                    else:
                                        Err(f"{ErrorCode.UNEXPECTED_ERROR.value}:  {e}")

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
                                    cfdi_relationship.is_cancellation = True
                                    cfdi_relationship.object_status_id =  Generico.ACTIVO.value
                                    repository_cfdi_relationship.cfdi_add_relationship(
                                        cfdi_relationship
                                    )

                                credit_note_query = select(CreditNote).where(
                                    CreditNote.credit_note_id == data.get("credit_note_id")
                                )
                                credit_note = session_manager.session.exec(credit_note_query).one()
                                credit_note.object_status_id = NotasDeCredito.POR_APLICAR.value
                                session_manager.session.add(credit_note)
                            
                            if (
                                data.get("subject_id") == Subjects.AFECTACION_DE_INGRESOS.value
                                and contract_repository.contract_exists_for_invoice(invoice_id)
                            ):
                                create_order(
                                    credit_note,
                                    data.get("credit_note_details"),
                                    data.get("credit_note_fixed_data"),
                                    invoice_id,
                                    contract_repository,
                                    domain_events
                                )

                            credit_note.balance = credit_note_repository.calc_credit_note_balance(str(credit_note.credit_note_id))
                            logger.debug(f"Credit note balance: {credit_note.balance}")
                            session_manager.session.add(credit_note)

                            DOMAIN_EVENTS[context["event"]] = domain_events    
                
                            return Ok(f"{OkMessage.CREDIT_NOTE_SUCCESS.value}: {str(tracking)}")
                        else:
                            return Err(f"{ErrorCode.UNEXPECTED_ERROR.value}: {str(tracking)} -- {e}")
                        
    except Exception as e:
        logger.error(e)
        return Err(f"{ErrorCode.UNEXPECTED_ERROR.value}:  {e}")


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
        is_exento = credit_note.iva_cat_taxes_id == Taxes.EXENTO.value
        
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
        tasa_cuota_value = None
        vat_withheld_entity = {}
        tasa_cuota_ieps_value = None
        ieps_entity = {}
        impuestos = []
        related_cfdi = []
        importe_ieps = 0.0
        retencion = []
        retencionBody = []
        generalPublic = {}
        renglon = 1
        body_set = []
        ieps_arr_details = []
        retencion_arr_details= []
        ieps_to_head = False
        whitheld_to_head = False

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
                meses=meses_entity.meses_sat,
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
            
            base = (Decimal(detail.get('subtotal', 0) or 0) + Decimal(detail.get('ieps_amount', 0) or 0)).quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP
            )
            traslado_concepto_body_set.append(TrasladoCreditNote(
                tasa_cuota="" if is_exento else str(iva_entity.tax_number),
                base = f"{base}",
                importe="" if is_exento else f'{Decimal(detail.get("iva_amount")):.2f}',
                factor="Exento" if is_exento else "Tasa",
                impuesto="002",
                codigo_multiple="TrasladoConcepto",
            ))

            if "ieps_cat_taxes_id" in detail and detail["ieps_cat_taxes_id"]:
                ieps_id = detail["ieps_cat_taxes_id"]
                ieps_entity = repository.get_data_by_id(CatTaxes, ieps_id)
                ieps_amount = Decimal(detail.get("ieps_amount", 0))
                tasa_cuota_ieps_value = str(ieps_entity.tax_number)
                
                if ieps_amount > 0:
                    ieps_arr_details.append(ieps_amount)
                    
                    traslado_ieps_body = TrasladoCreditNote(
                        tasa_cuota=str(ieps_entity.tax_number),
                        base=f"{Decimal(detail.get('subtotal')):.2f}",
                        importe = f"{Decimal(detail.get('ieps_amount')):.2f}",
                        factor="Tasa",
                        impuesto="003",
                        codigo_multiple="TrasladoConcepto"
                    )
                    
                    ieps_to_head = True
                    traslado_concepto_body_set.append(traslado_ieps_body)


            if "withheld_iva_cat_taxes_id" in detail and detail["withheld_iva_cat_taxes_id"]:
                vat_withheld_id = detail["withheld_iva_cat_taxes_id"]
                vat_withheld_entity = repository.get_data_by_id(CatTaxes, vat_withheld_id)
                retencion_arr_details.append(safe_decimal(detail.get("iva_amount_withheld")))
                tasa_cuota_value = str(vat_withheld_entity.tax_number)
                
                retencion_body = RetencionCreditNote(
                    tasa_cuota=str(vat_withheld_entity.tax_number),
                    base=f"{Decimal(detail.get('subtotal')):.2f}",
                    importe=str(round_up_totals(safe_decimal(credit_note.iva_amount_withheld))),
                    codigo_multiple="RetencionConcepto",
                    factor="Tasa",
                    impuesto="002"
                )

                whitheld_to_head = True
                retencionBody.append(retencion_body)
            
            body = BodyCreditNote(
                objeto_impuesto=iva_entity.objeto_impuesto,
                comentario=description,
                cuenta_predial="",
                cantidad = f"{Decimal(detail.get('quantity')):.2f}",
                concepto=description,
                importe=f"{Decimal(detail.get('subtotal')):.2f}",
                descripcion=description,
                precio_unitario=f"{Decimal(detail.get('subtotal')):.2f}",
                unidad_medida_m_u=clave_unidad_entity.description,
                producto_servicio=producto_servicio_entity.cat_producto_servicio,
                unidad_medida=clave_unidad_entity.claveunidad_sat,
                renglon=str(renglon),
                traslado=traslado_concepto_body_set,
                retencion=retencionBody,
            )
             
            renglon += 1
            body_set.append(body)
        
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
            retencion_header_set = TrasladoCreditNote(
                 tasa_cuota=tasa_cuota_value,
                base =f"{Decimal(credit_note.subtotal):.2f}",
                importe=str(round_up_totals(safe_decimal(credit_note.iva_amount_withheld))),
                factor="Tasa",
                impuesto="002",
                codigo_multiple="TrasladoConcepto"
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

        # DOMAIN_EVENTS["billing-collect.credit-note.create.in"][0]["data"] = (
        #     deep_type_to_string(xml_set.model_dump())
        # )
        domain_events.append({
            "event": "billing-collect.credit-note.created.out",
            "data": deep_type_to_string(xml_set.model_dump())
        })

        return electronic_next_val
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return Err(f"Unexpected error: {str(e)}")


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

        other_incomes_details= { 
            "other_income_detail_id": uuid7(),
            "cat_other_incomes_type_id": CatInvoiceTypes.OTROS_INGRESOS.value,
            "other_income_detail_date": credit_note.credit_note_date,
            "program_id": "",
            "cat_program_section_id": "",
            "cat_coverage_type_id": "",
            "other_income_detail_amount": f"-{Decimal(credit_note_details.subtotal):.2f}",
            "channel_id": "", 
            "channel_group_id": "", 
            "cat_network_id": "", 
            "cat_country_id": "", 
            "cat_state_id": "",
            "description_detail": "AJUSTE DE INGRESOS", 
            "is_invoiced": False, 
            "is_timbre_prensa": False, 
            "cat_profitability_destination_id": "0196d618-776a-77cd-a434-779249aa214a",
            "special_event_id": "", 
            "object_status_id": Generico.ACTIVO.value,
            "accounting_date": "", 
            "cat_transmitter_id": "", 
            "center_cost": "", 
            "sap_account_id": "", 
            "status_sap": "", 
            "profit_amount": "0", 
            "accounting_document_number": "", 
            "credit_note_id": credit_note. credit_note_id,
            "credit_note_folio": credit_note_fixed_data.formatted_folio,
            "external_id": "" 
        }

        data_json = { 
            "payload": { 
                "customer_id": credit_note.customer_id ,
                "begin_date": credit_note. credit_note_date,
                "contract_id": contract_id,
                "cat_moneda_sat_id": credit_note.moneda_sat_id,
                "order_description": "AJUSTE DE INGRESOS", 
                "order_id": uuid7(),
                "total_amount": f"-{Decimal(credit_note.total):.2f}",
                "subsidiary_id": credit_note.subsidiary_id,
                "business_area_id": business_area_id, 
                "is_monterrey": False, 
                "end_date": credit_note. credit_note_date,
                "object_status_id": "01905186-4ff0-7041-93a3-404eff394ff9", 
                "order_detail_id": uuid7(),
                "external_id": "", 
                "cat_tax_id": credit_note.iva_cat_taxes_id,
                "other_incomes_details": [other_incomes_details] 
                } 
            }
        print("------------------------")
        print(data_json)
        logger.info(f"{data_json}")
        print("------------------------")

        domain_events.append({
            "event": "sales.other_incomes.create.in",
            "data": replace_to_str(data_json)
        })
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
