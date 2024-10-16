import logging
import pendulum
from result import Err, Ok
from datetime import datetime
from sqlmodel import select, func
from sqlalchemy.orm import aliased
from sqlalchemy import Table, MetaData, case, extract

from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.payments.payments import Payment
from domain.utils.responses import PaginationTest

from ..base_repository import BaseRepository
from domain.entities.filter import FilterBilling
from domain.entities.catalogs.cat_motivocancelacion_sat import CatMotivocancelacionSat
from domain.entities.models import PaymentInvoice
from domain.entities.credit.credit import CreditNote
from domain.entities.companies.company import Company
from domain.utils.constants import SCHEMA_BILLING, TZ
from domain.entities.invoice.invoices import Invoices
from domain.utils.response_message import ErrorMessage
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.contracts.contracts import Contract
from utils.ModelsResponses.invoice import InvoicesOutput
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.customers.customers import Customers
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.entities.catalogs.cat_status import CatStatus
from domain.strategies.invoice_strategy import InvoiceStrategy
from domain.utils.data_sanitization_utils import sanatize_data
from domain.repositories.credit.credit import CreditNoteInvoice
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.billing_policy_setup import PolicySetup
from domain.utils.query_builder import QueryBuilder, apply_strategies
from domain.entities.contracts.contracts_invoice import ContractsInvoice
from domain.utils.status_enums import Facturas, Generico, NotasDeCredito
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.catalogs.cat_conversion_type import cat_conversion_type
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_productos_servicios_sat import CatProductosServiciosSat
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat 
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat 
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.invoice.invoice_cuenta_terceros import InvoiceCuentaTerceros
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.promissory_note.invoice_promissory_note import (
    InvoicePromissoryNote,
)
from domain.entities.credit.credit import (
    CfdisRelationship
)
from domain.entities.filter import (
    FilterInvoiceForCFDIRelationship,
    FilterPolicyByClassification)
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.entities.filter import (
    FilterInvoicesByCompanyClientYear
)
from typing import List

logger = logging.getLogger(__name__)


class InvoiceRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def delete_invoice_relationships(self, invoice_id):
        query = select(ContractsInvoice).where(ContractsInvoice.invoice_id == invoice_id)
        results = self.session_manager.session.exec(query).all()
        
        for result in results:
            self.session_manager.session.delete(result)

    def force_cancel_invoice(self, data, user):
        invoice_id = data.get("general_cancellation_data").get("document_uuid")

        query = select(Invoices).where(Invoices.invoice_id == invoice_id)
        current_invoice = self.session_manager.session.exec(query).one()

        current_invoice.cancellation_user = user
        current_invoice.date_cancel = pendulum.now(tz=TZ)
        current_invoice.cat_reasons_cancellation_id = data.get("interfactura_cancellation_data").get("cancellation_reason_uuid")
        current_invoice.reason_cancellation_forced = data.get("interfactura_cancellation_data").get("cancellation_comments")
        current_invoice.object_status_id = Facturas.CANCELADO.value
  
    def check_invoice_usage(self, invoice_id):
        query = select(Invoices.object_status_id).where(
            Invoices.invoice_id == invoice_id
        )
        current_invoice = self.session_manager.session.exec(query).first()

        query = select(CreditNoteInvoice).where(
            CreditNoteInvoice.invoice_id == invoice_id
        )
        appears_in_credit_notes = self.session_manager.session.exec(query).all()

        query = select(PaymentInvoice).where(PaymentInvoice.invoice_id == invoice_id)
        appears_in_payments = self.session_manager.session.exec(query).all()

        query = select(InvoiceFixData).where(
            InvoiceFixData.invoice_id == invoice_id
        ).where(InvoiceFixData.formatted_folio != None)
        is_stamped = self.session_manager.session.exec(query).all()

        # Determinar las condiciones para cancelar o forzar cancelación
        is_pending_payment = str(current_invoice) == Facturas.PENDIENTE_DE_PAGO.value
        no_credit_notes = len(appears_in_credit_notes) == 0
        no_payments = len(appears_in_payments) == 0
        has_stamp = len(is_stamped) > 0

        res = {
        "is_cancellable": is_pending_payment and no_credit_notes and no_payments and has_stamp,
        "is_forced_cancellable": is_pending_payment or str(current_invoice) == Facturas.ENV_CANCELACION.value
        }
        
        return Ok(res)

    def insert(self, data_entity):
            self.session_manager.session.add(data_entity)
    ## Invoice Detail
    def get_invoice_detail_by_invoice_id(self, invoice_id):
                    try:
                        query = (
                            select(
                                # Información de la factura
                                Invoices.invoice_id,
                                Invoices.date_invoice,
                                Invoices.subtotal,
                                Invoices.total,
                                Invoices.iva_amount,
                                Invoices.discount,
                                Invoices.observations,
                                Invoices.is_electronic,
                                Invoices.cost_center,

                                # Información del cliente o receptor
                                CustomerNames.customer_name,
                                CustomerNames.rfc,

                                # Clasificación de la factura
                                InvoiceClassification.cat_invoice_type_id,
                                InvoiceClassification.cat_invoice_subcategory_id,
                                InvoiceClassification.cat_invoice_operation_class_id,
                                

                                # Detalles de la factura (conceptos)
                                InvoiceDetails.invoice_detail_id,
                                InvoiceDetails.quantity,
                                InvoiceDetails.unit_price,
                                InvoiceDetails.discount.label('discount_1'),
                                InvoiceDetails.description,
                                InvoiceDetails.cost_center,
                                CatProductosServiciosSat.descripcion.label("producto_servicio_description"),
                                CatClaveunidadSat.description.label("unidad_description"),
                                CatClaveunidadSat.cat_claveunidad_sat_id,
                                CatClaveunidadSat.claveunidad_sat,

                                # Impuestos aplicados
                                InvoiceDetails.iva_amount.label('ivaCalculado'),
                                InvoiceDetails.ieps_amount,
                                InvoiceDetails.iva_amount_withheld,
                                
                                # Información adicional del cliente
                                Customers.customer_id,
                                CustomerAddress.customer_address_id,
                                Customers.name,
                                Customers.short_name,
                                CustomerAddress.street,
                                CustomerAddress.neighborhood,
                                CustomerAddress.outdoor_number,
                                CustomerAddress.zip_code,
                                CustomerAddress.indoor_number,
                                CustomerAddress.state,
                                CustomerAddress.country,
                                
                                
                                # Régimen fiscal
                                CatRegimenfiscalSat.name.label("regimen_fiscal"),
                                # cuenta predial 
                                InvoiceDetails.cuenta_predial_numero,

                                InvoiceDetails.ieps_cat_taxes_id,                   
                                InvoiceDetails.withheld_iva_cat_taxes_id,           
                                CustomerAddress.cat_region_id,  
                                Customers.rfc.label("rfc_cliente"),                 
                                CatRegimenfiscalSat.cat_regimenfiscal_sat_id.label("taxRegimen"),
                                CustomerAddress.zip_code.label("postalCode"),        
                                Customers.name.label("companyName"),
                                InvoiceDetails.objeto_impuesto,
                                Invoices.company_id,  
                                CatMetodoPagoSat.cat_metodopago_sat_id.label("metodo_pago"),
                                InvoiceDetails.subtotal,
                                CatTaxes.tax_number,
                                InvoiceDetails.total,
                                InvoiceDetails.cat_producto_servicio_id,
                                CatProductosServiciosSat.descripcion,
                                CatProductosServiciosSat.cat_producto_servicio_id,
                                CatProductosServiciosSat.cat_producto_servicio,
                                CatProductosServiciosSat.ieps_trasladado,
                                CatProductosServiciosSat.object_status_id,
                                CatProductosServiciosSat.iva_trasladado,
                                CatProductosServiciosSat.palabras_similares,
                                # Serie
                                CatSeries.cat_serie_id,
                                # Información del contrato relacionado (contract_id)
                                ContractsInvoice.contract_id.label("contract_id"),                             
                                # Relacion con impuestos (desde invoice_details)
                                Invoices.iva_cat_taxes_id,  
                                CatTaxes.tax_number.label("tax_number"),
                                Invoices.exchange_rate,
                                Invoices.cat_moneda_sat_id,
                                Invoices.cat_formapago_sat_id.label("forma_pago"),
                                # Información del uso de CFDI desde invoice_fixed_data
                                CatUsocfdiSat.cat_usocfdi_sat_id,
                                Invoices.business_area_id,
                                InvoiceClassification.cat_payment_invoice_id,
                                  # Condición para verificar si existe información de cuenta a terceros
                                case(
                                    (InvoiceCuentaTerceros.invoice_cuenta_terceros_id.isnot(None), True),
                                    else_=False
                                ).label("has_third_party_account"),

                                # Campos adicionales de InvoiceCuentaTerceros
                                InvoiceCuentaTerceros.cat_regimenfiscal_sat_id,
                                InvoiceCuentaTerceros.name,
                                InvoiceCuentaTerceros.rfc,
                                InvoiceCuentaTerceros.cp
                                
                                
                            )
                            .join(InvoiceDetails, InvoiceDetails.invoice_id == Invoices.invoice_id)
                            .outerjoin(CatProductosServiciosSat, InvoiceDetails.cat_producto_servicio_id == CatProductosServiciosSat.cat_producto_servicio_id)
                            .outerjoin(CatClaveunidadSat, InvoiceDetails.cat_claveunidad_sat_id == CatClaveunidadSat.cat_claveunidad_sat_id)
                            .outerjoin(InvoiceClassification, Invoices.invoice_id == InvoiceClassification.invoice_id)
                            .join(InvoiceFixData, InvoiceFixData.invoice_id == Invoices.invoice_id)
                            .join(CustomerNames, CustomerNames.customer_name_id == InvoiceFixData.customer_name_id)
                            .join(Customers, Customers.customer_id == CustomerNames.customer_id)
                            .outerjoin(CustomerAddress, CustomerAddress.customer_address_id == InvoiceFixData.customer_address_id)
                            .outerjoin(CatRegimenfiscalSat, InvoiceFixData.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id)
                            .join(CatMetodoPagoSat, CatMetodoPagoSat.cat_metodopago_sat_id == Invoices.cat_metodopago_sat_id)
                            .join(CatSeries, Invoices.cat_serie_id == CatSeries.cat_serie_id, isouter=True)
                            .join(ContractsInvoice, ContractsInvoice.invoice_id == Invoices.invoice_id, isouter=True)
                            .join(CatTaxes, CatTaxes.cat_tax_id == Invoices.iva_cat_taxes_id)
                            .join(CatUsocfdiSat, InvoiceFixData.cat_usocfdi_sat_id == CatUsocfdiSat.cat_usocfdi_sat_id)
                            .outerjoin(InvoiceCuentaTerceros, InvoiceCuentaTerceros.invoice_id == InvoiceDetails.invoice_id )
                            .where(Invoices.invoice_id == invoice_id)
                        )

                        # Ejecutar la consulta
                        results = self.session.session.execute(query).fetchall()

                        # Transformar los resultados en un diccionario
                        invoice_dict = {}
                        concepts = []
                        concept_ids = set()  # Para rastrear los IDs de los conceptos ya agregados

                        for row in results:
                            if not invoice_dict:
                                invoice_dict = {
                                    "invoice_id": row[0],
                                    "date_invoice": row[1],
                                    "subtotal": row[2],
                                    "total": row[3],
                                    "iva_amount": row[4],
                                    "discount": row[5],
                                    "observations": row[6],
                                    "is_electronic": row[7],
                                    "cost_center": row[8],
                                    "cat_serie_id": row[60],
                                    "contract_id": row[61],
                                    "cat_tax_id": row[62],
                                    "tax_number": row[63],
                                    "exchange_rate": row[64],
                                    "cat_moneda_sat":{
                                    "cat_moneda_sat_id": row[65],
                                    },
                                    "forma_pago": row[66],
                                    "cat_usocfdi_sat_id": row[67], 
                                    "business_area_id": row[68],
                                    "customer": {
                                        "name": row[9],
                                        "rfc": row[10]
                                    },
                                    "classification": {
                                        "cat_invoice_type_id": row[11],
                                        "cat_invoice_subcategory_id": row[12],
                                        "cat_invoice_operation_class_id": row[13],
                                        "cat_payment_invoice_id": row[69]
                                    },
                                    "customer_name_client": {
                                        "customer_id": row[26],
                                        "customer_address_id": row[27],
                                        "name": row[28],
                                        "short_name": row[29],
                                        "street": row[30],
                                        "neighborhood": row[31],
                                        "outdoor_number": row[32],
                                        "zip_code": row[33],
                                        "indoor_number": row[34],
                                        "state": row[35],
                                        "country": row[36],
                                        "regimen_fiscal": row[37]
                                    },
                                    "company_id": row[47],
                                    "metodo_pago": row[48],
                                    "concepts": []
                                }

                            # Evitar añadir conceptos duplicados
                            if row[14] not in concept_ids:
                                concept = {
                                    "invoice_detail_id": row[14],
                                    "quantity": row[15],
                                    "unit_price": row[16],
                                    "discount": row[17],
                                    "description": row[18],
                                    "producto_servicio_value": row[19],
                                    "unitMeasure": {
                                        "cat_claveunidad_sat_id": row[21],
                                        "claveunidad_sat": row[22],
                                        "description": row[20],
                                    },
                                    "ivaCalculado": row[23],
                                    "ieps_amount": row[24],
                                    "iva_amount_withheld": row[25],
                                    "cuenta_predial_numero": row[38],
                                    "ieps_cat_taxes_id": row[39],        
                                    "withheld_iva_cat_taxes_id": row[40], 
                                    "thirdPartyAccount": row[41],        
                                    "rfc": row[42],                      
                                    "taxRegimen": row[43],               
                                    "postalCode": row[44],               
                                    "companyName": row[45],              
                                    "objeto_impuesto": row[46],
                                    "subtotal": row[49],
                                    "iepsCalculado": row[50],  
                                    "total": row[51],
                                    "cat_producto_servicio_id": row[52],
                                    "cat_producto_servicio": {
                                        "cat_producto_servicio_id": row[54],
                                        "cat_producto_servicio": row[55],
                                        "ieps_trasladado": row[56],
                                        "object_status_id": row[57],
                                        "iva_trasladado": row[58],
                                        "palabras_similares": row[59],
                                        "descripcion": row[19]
                                    },
                                    "unidad_medida_m_u": row[53],
                                      # Información de cuenta a terceros para cada concepto
                                    "thirdPartyAccount": row[70], 
                                    "third_party": {
                                        "cat_regimenfiscal_sat_id": row[71],
                                        "name": row[72],
                                        "rfc": row[73],
                                        "cp": row[74]
                                    },
                                    
                                }
                                concepts.append(concept)
                                concept_ids.add(row[14])  # Agregar el ID del concepto para rastrear duplicados

                        invoice_dict["concepts"] = concepts
                        return invoice_dict

                    except Exception as e:
                        logger.error(f"Error fetching invoice details: {str(e)}")
                        return {"error": f"Unexpected error: {str(e)}"}


    def update_invoice(self, updatedInvoice: Invoices, updatedDetails: List[InvoiceDetails], updatedClassification: InvoiceClassification):
        queryInvoices = select(Invoices).where(Invoices.invoice_id == updatedInvoice.invoice_id)
        currInvoice = self.session_manager.session.exec(queryInvoices).one()
        currInvoice.cost_center = updatedInvoice.cost_center
        timezone = "America/Mexico_City"
        currInvoice.updated_at = pendulum.now(timezone)

        for detail_data in updatedDetails:
            queryDetails = select(InvoiceDetails).where(InvoiceDetails.invoice_detail_id == detail_data.invoice_detail_id)
            currDetail = self.session_manager.session.exec(queryDetails).one()
            currDetail.cost_center = detail_data.cost_center
            timezone = "America/Mexico_City"
            currDetail.updated_at = pendulum.now(timezone)
            self.session_manager.session.merge(currDetail)

        queryClassification = select(InvoiceClassification).where(InvoiceClassification.invoice_id == updatedInvoice.invoice_id)
        currClassification = self.session_manager.session.exec(queryClassification).one()
        currClassification.cat_payment_invoice_id = updatedClassification.cat_payment_invoice_id
        currClassification.cat_invoice_type_id = updatedClassification.cat_invoice_type_id
        currClassification.cat_invoice_subcategory_id = updatedClassification.cat_invoice_subcategory_id
        currClassification.cat_invoice_operation_class_id = updatedClassification.cat_invoice_operation_class_id
        timezone = "America/Mexico_City"
        currClassification.updated_at = pendulum.now(timezone)

        self.session_manager.session.merge(currClassification)
        self.session_manager.session.commit()

        self.session_manager.session.refresh(currInvoice)
        self.session_manager.session.refresh(currClassification)


        
    def get_invoice_classification_by_invoice_id(self, invoice_id):

        invoice_classification = InvoiceClassification.__table__


        stmt = (
            select(
                invoice_classification.c.invoice_id,
                invoice_classification.c.invoice_classification_id,
                invoice_classification.c.cat_invoice_type_id,
                invoice_classification.c.cat_invoice_subcategory_id,
                invoice_classification.c.cat_invoice_operation_class_id,
                invoice_classification.c.cat_payment_invoice_id,
                invoice_classification.c.object_status_id,
               
            )
            .select_from(invoice_classification)
            .where(invoice_classification.c.invoice_id == invoice_id)
        )
        results = self.session.session.execute(stmt).fetchall()
        return results

    def get_invoices_base_all(self):
        invoices = Invoices.__table__
        invoice_fixed_data = Table(
            "invoice_fixed_data",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        general_public = Table(
            "general_public",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        invoice_details = Table(
            "invoice_details",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_moneda_sat = Table(
            "cat_moneda_sat",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )
        cat_formapago_sat = Table(
            "cat_formapago_sat",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )
        cat_metodopago_sat = Table(
            "cat_metodopago_sat",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_usocfdi_sat = Table(
            "cat_usocfdi_sat",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_iva = Table(
            "cat_taxes",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_ieps = Table(
            "cat_taxes",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )
        cat_witheld = Table(
            "cat_taxes",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        companies = Table(
            "companies",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        customer_names = Table(
            "customer_names",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_regimenfiscal_sat = Table(
            "cat_regimenfiscal_sat",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_invoice_types = Table(
            "cat_invoice_types",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_payment_invoice = Table(
            "cat_payment_invoice",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_invoice_subcategories = Table(
            "cat_invoice_subcategories",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_invoice_operation_class = Table(
            "cat_invoice_operation_class",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        invoice_classification = Table(
            "invoice_classification",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        stmt = (
            select(
                invoice_details.c.invoice_id,
                invoices.c.folio,
                invoices.c.customer_id,
                invoices.c.date_invoice,
                invoices.c.subtotal,
                invoices.c.total,
                invoices.c.iva_amount,
                invoices.c.observations,
                invoices.c.cost_center,
                invoices.c.exchange_rate,
                invoices.c.payment_condition,
                invoices.c.requesting_user,
                invoice_fixed_data.c.rfc,
                invoice_fixed_data.c.name,
                invoice_fixed_data.c.short_name,
                invoice_fixed_data.c.domicilio,
                invoice_fixed_data.c.cp,
                invoice_fixed_data.c.usocfdi_sat,
                general_public.c.year,
                cat_moneda_sat.c.c_moneda,
                cat_moneda_sat.c.name.label("moneda_name"),
                cat_moneda_sat.c.short_name.label("moneda_short_name"),
                cat_metodopago_sat.c.metodopago_sat,
                cat_metodopago_sat.c.name.label("metodo_pago_name"),
                cat_formapago_sat.c.formapago_sat,
                cat_formapago_sat.c.name.label("forma_pago_name"),
                cat_usocfdi_sat.c.usocfdi_sat,
                cat_usocfdi_sat.c.name.label("uso_cfdi_name"),
                cat_iva.c.name.label("cat_iva_name"),
                companies.c.company_id,
                companies.c.name.label("company_name"),
                companies.c.short_name.label("company_short_name"),
                customer_names.c.customer_name,
                cat_regimenfiscal_sat.c.regimenfiscal_sat,
                cat_regimenfiscal_sat.c.long_name.label("regimenfiscal_name"),
                cat_payment_invoice.c.name.label("payment_invoice_name"),
                cat_invoice_subcategories.c.name.label("invoice_subcategories_name"),
                cat_invoice_operation_class.c.name.label("operation_class_name"),
                cat_invoice_types.c.name.label("invoice_types_name"),
                func.count(invoice_details.c.invoice_id).label("number_of_details"),
                func.array_agg(func.json_build_object()).label("invoice_details"),
            )
            .select_from(
                invoices.join(
                    invoice_fixed_data,
                    invoices.c.invoice_id == invoice_fixed_data.c.invoice_id,
                )
                .outerjoin(
                    general_public,
                    invoices.c.invoice_id == general_public.c.document_id,
                )
                .join(
                    invoice_details,
                    invoices.c.invoice_id == invoice_details.c.invoice_id,
                )
                .join(
                    cat_moneda_sat,
                    cat_moneda_sat.c.cat_moneda_sat_id == invoices.c.cat_moneda_sat_id,
                )
                .join(
                    cat_formapago_sat,
                    cat_formapago_sat.c.cat_formapago_sat_id
                    == invoices.c.cat_formapago_sat_id,
                )
                .join(
                    cat_metodopago_sat,
                    cat_metodopago_sat.c.cat_metodopago_sat_id
                    == invoices.c.cat_metodopago_sat_id,
                )
                .join(
                    cat_usocfdi_sat,
                    cat_usocfdi_sat.c.cat_usocfdi_sat_id
                    == invoice_fixed_data.c.cat_usocfdi_sat_id,
                )
                .join(cat_iva, cat_iva.c.cat_tax_id == invoices.c.iva_cat_taxes_id)
                .join(companies, companies.c.company_id == invoices.c.company_id)
                .join(
                    customer_names,
                    customer_names.c.customer_name_id
                    == invoice_fixed_data.c.customer_name_id,
                )
                .join(
                    cat_regimenfiscal_sat,
                    cat_regimenfiscal_sat.c.cat_regimenfiscal_sat_id
                    == invoice_fixed_data.c.cat_regimenfiscal_sat_id,
                )
                .join(
                    invoice_classification,
                    invoice_classification.c.invoice_id == invoices.c.invoice_id,
                )
                .join(
                    cat_invoice_types,
                    cat_invoice_types.c.cat_invoice_type_id
                    == invoice_classification.c.cat_invoice_type_id,
                )
                .join(
                    cat_payment_invoice,
                    cat_payment_invoice.c.cat_payment_invoice_id
                    == invoice_classification.c.cat_payment_invoice_id,
                )
                .join(
                    cat_invoice_subcategories,
                    cat_invoice_subcategories.c.cat_invoice_subcategory_id
                    == invoice_classification.c.cat_invoice_subcategory_id,
                )
                .join(
                    cat_invoice_operation_class,
                    cat_invoice_operation_class.c.cat_invoice_operation_class_id
                    == invoice_classification.c.cat_invoice_operation_class_id,
                )
            )
            .group_by(
                invoice_details.c.invoice_id,
                invoices.c.folio,
                invoices.c.customer_id,
                invoices.c.date_invoice,
                invoices.c.subtotal,
                invoices.c.total,
                invoices.c.iva_amount,
                invoices.c.observations,
                invoices.c.cost_center,
                invoices.c.exchange_rate,
                invoices.c.payment_condition,
                invoices.c.requesting_user,
                invoice_fixed_data.c.rfc,
                invoice_fixed_data.c.name,
                invoice_fixed_data.c.short_name,
                invoice_fixed_data.c.domicilio,
                invoice_fixed_data.c.cp,
                invoice_fixed_data.c.usocfdi_sat,
                general_public.c.year,
                cat_moneda_sat.c.c_moneda,
                cat_moneda_sat.c.name,
                cat_moneda_sat.c.short_name,
                cat_metodopago_sat.c.metodopago_sat,
                cat_metodopago_sat.c.name,
                cat_formapago_sat.c.formapago_sat,
                cat_formapago_sat.c.name,
                cat_usocfdi_sat.c.usocfdi_sat,
                cat_usocfdi_sat.c.name,
                cat_iva.c.name,
                companies.c.company_id,
                companies.c.name,
                companies.c.short_name,
                customer_names.c.customer_name,
                cat_regimenfiscal_sat.c.regimenfiscal_sat,
                cat_regimenfiscal_sat.c.long_name,
                cat_payment_invoice.c.name,
                cat_invoice_subcategories.c.name,
                cat_invoice_operation_class.c.name,
                cat_invoice_types.c.name,
            )
        )
        results = self.session.session.execute(stmt).fetchall()
        return results

    def get_invoices_by_filters(self, filters: FilterBilling):
        query = (
            select(
                Invoices.invoice_id,
                Invoices.date_invoice,
                Invoices.iva_amount,
                Invoices.iva_amount_withheld,
                Invoices.ieps_amount,
                Invoices.exchange_rate,
                Invoices.payment_condition,
                Invoices.observations,
                Invoices.folio,
                Invoices.is_electronic,
                Invoices.total,
                Invoices.subtotal,
                Invoices.cost_center,
                InvoiceFixData.name.label("customer"),
                func.string_agg(Contract.short_name, ", ").label("contracts"),# Concatenar contratos separados por coma
                CustomerNames.customer_name,
                InvoiceFixData.short_name,
                InvoiceFixData.customer_id,
                InvoiceFixData.rfc,
                InvoiceFixData.formatted_folio,
                CatStatus.name.label("status"),
                CatMonedaSat.name.label("currency"),
                CatMonedaSat.short_name.label("cat_moneda_sat"),
                Invoices.company_id,
                Company.issuing_company_id,
                Company.name.label("company"),
                CatMetodoPagoSat.name.label("metodo_pago"),
                CatFormaPagoSat.name.label("forma_pago"),
                ElectronicPostmark.document_name,
                ElectronicPostmark.uuid_postmark,
                ElectronicPostmark.tracking_folio,
            )
            .join(InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id)
            .join(Company, Invoices.company_id == Company.company_id)
            .join(CatTaxes, Invoices.iva_cat_taxes_id == CatTaxes.cat_tax_id)
            .join(
                CatMonedaSat,
                Invoices.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
            )
            .join(
                CatMetodoPagoSat,
                Invoices.cat_metodopago_sat_id
                == CatMetodoPagoSat.cat_metodopago_sat_id,
            )
            .join(
                CatFormaPagoSat,
                Invoices.cat_formapago_sat_id == CatFormaPagoSat.cat_formapago_sat_id,
            )
            .join(
                ObjectStatus, Invoices.object_status_id == ObjectStatus.object_status_id
            )
            .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
            .join(
                CustomerNames,
                InvoiceFixData.customer_name_id == CustomerNames.customer_name_id,
            )
            .join(
                ContractsInvoice,
                ContractsInvoice.invoice_id == Invoices.invoice_id,
                isouter=True,
            )
            .join(
                Contract,
                Contract.contract_id == ContractsInvoice.contract_id,
                isouter=True,
            )
            .join(
                ElectronicPostmark,
                Invoices.invoice_id == ElectronicPostmark.cfdi_id,
                isouter=True,
            )
            .group_by(
                Invoices.invoice_id,
                InvoiceFixData.name,
                CustomerNames.customer_name,
                InvoiceFixData.short_name,
                InvoiceFixData.customer_id,
                InvoiceFixData.rfc,
                InvoiceFixData.formatted_folio,
                CatStatus.name,
                CatMonedaSat.name,
                CatMonedaSat.short_name,
                Company.issuing_company_id,
                Company.name,
                CatMetodoPagoSat.name,
                CatFormaPagoSat.name,
                ElectronicPostmark.document_name,
                ElectronicPostmark.uuid_postmark,
                ElectronicPostmark.tracking_folio,
            )
        )

        if filters.company_ids:
            query = query.where(Invoices.company_id.in_(filters.company_ids))
        if filters.object_status_ids:
            query = query.where(
                Invoices.object_status_id.in_(filters.object_status_ids)
            )
        if filters.customers_ids:
            query = query.where(Invoices.customer_id.in_(filters.customers_ids))
        if filters.coin_ids:
            query = query.where(Invoices.cat_moneda_sat_id.in_(filters.coin_ids))
        if filters.date_init and filters.date_end:
            date_init = datetime.strptime(filters.date_init, "%d/%m/%Y").date()
            date_end = datetime.strptime(filters.date_end, "%d/%m/%Y").date()
            query = query.where(
                func.date(Invoices.date_invoice).between(date_init, date_end)
            )
        if filters.folio_invoice_init and filters.folio_invoice_end:
            query = query.where(
                ElectronicPostmark.tracking_folio.between(
                    filters.folio_invoice_init, filters.folio_invoice_end
                )
            )
        if filters.amount_init and filters.amount_end:
            query = query.where(
                Invoices.total.between(filters.amount_init, filters.amount_end)
            )

        if filters.uuid_postmark:
            query = query.where(
                ElectronicPostmark.uuid_postmark == filters.uuid_postmark
            )

        pagination = PaginationTest(
            session=self.session.session,
            query=query,
            page=int(filters.page),
            per_page=int(filters.max_rows),
        )

        invoices_with_cancellation_status = []
        for invoice in pagination.items:
            cancellation_status = self.check_invoice_usage(invoice.invoice_id)
            invoice_data = invoice._asdict()

            invoice_data.update(cancellation_status.unwrap())

            invoices_with_cancellation_status.append(invoice_data)

        return {
            "total_records": pagination.total_records,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total_pages": pagination.total_pages,
            "next_page": pagination.next_page,
            "prev_page": pagination.prev_page,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
            "data": invoices_with_cancellation_status,
        }

    def get_invoices_for_credit_notes(self, filter: FilterBilling):
        CatTaxesIva = aliased(CatTaxes, name="cat_taxes_iva")
        CatTaxesIeps = aliased(CatTaxes, name="cat_taxes_ieps")
        CatTaxesWithheldIva = aliased(CatTaxes, name="cat_taxes_withheld_iva")

        query = (
            select(
                Invoices.invoice_id.label("invoice_id"),
                Invoices.folio,
                Invoices.customer_id,
                Invoices.object_status_id,
                Invoices.company_id,
                Invoices.subsidiary_id,
                Invoices.product_id,
                Invoices.date_invoice,
                Invoices.date_create,
                Invoices.date_upgrade,
                Invoices.subtotal,
                Invoices.total,
                Invoices.iva_amount,
                Invoices.ieps_amount,
                Invoices.iva_amount_withheld,
                Invoices.iva_cat_taxes_id,
                InvoiceDetails.ieps_cat_taxes_id,
                InvoiceDetails.withheld_iva_cat_taxes_id,
                Invoices.cat_metodopago_sat_id,
                Invoices.cat_formapago_sat_id,
                Invoices.cat_moneda_sat_id,
                Invoices.business_area,
                Invoices.observations,
                Invoices.exchange_rate,
                Invoices.payment_condition,
                Invoices.cost_center,
                Invoices.is_electronic,
                Invoices.requesting_user,
                Invoices.discount,
                Invoices.cat_invoice_outer_id_id,
                Invoices.type_retained,
                Invoices.amount_retained,
                Customers.short_name,
                CatMonedaSat.short_name.label("cat_moneda_sat_name"),
                CatTaxesIva.tax_number.label("iva_number"),
                CatTaxesIva.tax_percentage.label("iva_percentage"),
                CatTaxesIeps.tax_number.label("ieps_number"),
                CatTaxesIeps.tax_percentage.label("ieps_percentage"),
                CatTaxesWithheldIva.tax_number.label("withheld_iva_number"),
                CatTaxesWithheldIva.tax_percentage.label("withheld_iva_percentage"),
            )
            .select_from(Invoices)
            .join(
                Customers, Invoices.customer_id == Customers.customer_id, isouter=True
            )
            .join(
                CatMonedaSat,
                Invoices.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
                isouter=True,
            )
            .join(
                ObjectStatus,
                Invoices.object_status_id == ObjectStatus.object_status_id,
                isouter=True,
            )
            .where(
                (Invoices.object_status_id == Facturas.PENDIENTE_DE_PAGO.value)
                | (Invoices.object_status_id == Facturas.PAGADA_PARCIALMENTE.value)
            )
            .join(
                CatStatus,
                ObjectStatus.cat_status_id == CatStatus.cat_status_id,
                isouter=True,
            )
            .join(
                InvoiceDetails,
                Invoices.invoice_id == InvoiceDetails.invoice_id,
                isouter=True,
            )
            .join(
                CatTaxesIva,
                Invoices.iva_cat_taxes_id == CatTaxesIva.cat_tax_id,
                isouter=True,
            )
            .join(
                CatTaxesIeps,
                InvoiceDetails.ieps_cat_taxes_id == CatTaxesIeps.cat_tax_id,
                isouter=True,
            )
            .join(
                CatTaxesWithheldIva,
                InvoiceDetails.withheld_iva_cat_taxes_id
                == CatTaxesWithheldIva.cat_tax_id,
                isouter=True,
            )
        )

        if filter.date_init:
            date_init = datetime.strptime(filter.date_init, "%d/%m/%Y")
            query = query.where(Invoices.date_invoice >= date_init)

        if filter.date_end:
            date_end = datetime.strptime(
                filter.date_end + " 23:59:59.999999-0600", "%d/%m/%Y %H:%M:%S.%f%z"
            )
            query = query.where(Invoices.date_invoice <= date_end)

        raw_invoices = self.session.session.execute(query).all()

        invoices = []
        for item in raw_invoices:
            invoice_dict = item._asdict()
            invoices.append(invoice_dict)
        if len(invoices) > 0:
            updated_invoices = []
            for item in invoices:
                balance, total = InvoiceBalanceRepository(
                    self.session.session
                ).calc_invoice_balance(item.get("invoice_id"))

                if balance is not None and balance > 0:
                    item["balance"] = balance
                    updated_invoices.append(item)

        return updated_invoices

    def get_object_status_ids(self):
        query = select(ObjectStatus.object_status_id, CatStatus.name).join(
            CatStatus,
            ObjectStatus.cat_status_id == CatStatus.cat_status_id,
            isouter=True,
        )

        return self.session.session.exec(query).mappings().all()

    def get_relationship_cfdi_filter(self, filter: FilterInvoiceForCFDIRelationship):
        query = (
            select(
                Invoices.invoice_id.label("id"),
                Invoices.date_invoice,
                Invoices.subtotal,
                Invoices.iva_amount,
                Invoices.total,
                InvoiceFixData.formatted_folio,
                Contract.contract_id,
                Contract.name.label("contract_name"),
                Customers.customer_id,
                Customers.name.label("customer_name"),
                CatStatus.name.label("cat_status_name"),
                CatMonedaSat.short_name.label("cat_moneda_name"),
                ElectronicPostmark.tracking_folio,
                func.count(PaymentInvoice.invoice_id).label("payment_used"),
                func.count(CreditNoteInvoice.invoice_id).label("credit_note_used"),
                func.count(InvoicePromissoryNote.invoice_id).label(
                    "promissory_note_used"
                ),
            )
            .join(
                InvoiceFixData,
                Invoices.invoice_id == InvoiceFixData.invoice_id,
                isouter=True,
            )
            .join(
                PaymentInvoice,
                Invoices.invoice_id == PaymentInvoice.invoice_id,
                isouter=True,
            )
            .join(
                CreditNoteInvoice,
                Invoices.invoice_id == CreditNoteInvoice.invoice_id,
                isouter=True,
            )
            .join(
                InvoicePromissoryNote,
                Invoices.invoice_id == InvoicePromissoryNote.invoice_id,
                isouter=True,
            )
            .join(
                Customers,
                Invoices.customer_id == Customers.customer_id,
                isouter=True
            )
            .join(
                ObjectStatus,
                Invoices.object_status_id == ObjectStatus.object_status_id,
                isouter=True,
            )
            .join(
                CatStatus,
                ObjectStatus.cat_status_id == CatStatus.cat_status_id,
                isouter=True,
            )
            .join(
                CatMonedaSat,
                Invoices.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
                isouter=True,
            )
            .join(
                ContractsInvoice,
                Invoices.invoice_id == ContractsInvoice.invoice_id,
                isouter=True,
            )
            .join(
                Contract,
                ContractsInvoice.contract_id == Contract.contract_id,
                isouter=True,
            )
            .join(
                ElectronicPostmark,
                Invoices.invoice_id == ElectronicPostmark.cfdi_id,
                isouter=True,
            )
            .where(
                Invoices.date_invoice.between(
                    filter.date_invoice_init, filter.date_invoice_end
                )
            )
            .where(Invoices.company_id == filter.company_id)
            .where(Invoices.subsidiary_id == filter.subsidiary_id)
            .where(ObjectStatus.object_status_id == Facturas.PENDIENTE_DE_PAGO.value)        
            .where(InvoiceFixData.formatted_folio != None)
            .group_by(
                Invoices.invoice_id,
                Invoices.date_invoice,
                Invoices.subtotal,
                Invoices.iva_amount,
                Invoices.total,
                InvoiceFixData.formatted_folio,
                Contract.name,
                Contract.contract_id,
                Customers.customer_id,
                CatStatus.name,
                CatMonedaSat.short_name,
                Contract.name,
                ElectronicPostmark.tracking_folio,
            )
            .offset(filter.offset)
            .limit(filter.limit)
        )

        if filter.contract_id:
            query = query.where(Contract.contract_id == filter.contract_id)
        if filter.customer_id:
            query = query.where(Invoices.customer_id == filter.customer_id)

        results = sanatize_data(self.session_manager.session.exec(query).all())

        return results

    def get_policy_name_by_classification(self, filter: FilterPolicyByClassification):
        if (
            not filter.cat_invoice_type_id
            or not filter.cat_invoice_subcategory_id
            or not filter.cat_invoice_operation_class_id
            or not filter.cat_payment_invoice_id
        ):
            return []

        active_status_uuid = Generico.ACTIVO.value
        query = select(PolicySetup).where(
            PolicySetup.object_status_id == active_status_uuid
        )

        if filter.cat_invoice_type_id:
            query = query.where(
                PolicySetup.cat_invoice_type_id == filter.cat_invoice_type_id
            )
        if filter.cat_invoice_subcategory_id:
            query = query.where(
                PolicySetup.cat_invoice_subcategory_id
                == filter.cat_invoice_subcategory_id
            )
        if filter.cat_invoice_operation_class_id:
            query = query.where(
                PolicySetup.cat_invoice_operation_class_id
                == filter.cat_invoice_operation_class_id
            )
        if filter.cat_payment_invoice_id:
            query = query.where(
                PolicySetup.cat_payment_invoice_id == filter.cat_payment_invoice_id
            )

        results = self.session_manager.session.exec(query).all()

        return [
            {
                "billing_policy_setup_id": policy.billing_policy_setup_id,
                "name": policy.name,
                "description": policy.description,
            }
            for policy in results
        ]

    def invoice_update_by_postmark(self, cfdi_id, folio, user):
        table = Invoices
        query_builder = QueryBuilder(table)
        query_builder.add_select_columns(Invoices.invoice_id, Invoices)

        query_builder.add_condition_if_present(Invoices.invoice_id, cfdi_id)
        query = query_builder.build()
        invoice_results = self.session_manager.session.execute(query).mappings().all()
        invoice_id = None
        for invoice_result in invoice_results:
            invoice_instance = self.session_manager.session.get(
                Invoices, invoice_result["invoice_id"]
            )
            invoice_id = invoice_result["invoice_id"]
            if invoice_instance:
                invoice_instance.folio = folio
                invoice_instance.updated_at = pendulum.now(tz=TZ)
                invoice_instance.updated_by = user
                invoice_instance.object_status_id = Facturas.PENDIENTE_DE_PAGO.value

        self.session_manager.session.commit()
        query = query_builder.build()

        query = select(InvoiceFixData).where(InvoiceFixData.invoice_id == cfdi_id)
        results = self.session_manager.session.exec(query).all()
        for invoice_fixed_data_result in results:
            if invoice_fixed_data_result:
                invoice_fixed_data_result.updated_at = pendulum.now(tz=TZ)
                invoice_fixed_data_result.updated_by = user

        self.session_manager.session.commit()
        query = query_builder.build()

        table = InvoiceFixData
        strategies = [InvoiceStrategy()]
        query_builder = QueryBuilder(table)

        apply_strategies(query_builder, strategies, table)
        query_builder.add_join(
            Company,
            Invoices.company_id == Company.company_id,
            is_outer=True,
        )
        query_builder.add_join(
            CatSeries,
            Invoices.cat_serie_id == CatSeries.cat_serie_id,
            is_outer=True,
        )
        query_builder.add_select_columns(
            Invoices.folio,
            InvoiceFixData,
            Company.short_name.label("company_short_name"),
            CatSeries.short_name.label("cat_series_short_name"),
        )
        query_builder.add_condition_if_present(Invoices.invoice_id, invoice_id)
        query = query_builder.build()
        return query

    def get_invoice_to_complement(self):
        payment_invoice = select(Invoices).join(
            PaymentInvoice, PaymentInvoice.invoice_id == Invoices.invoice_id
        )
        credit_note_invoice = (
            select(Invoices)
            .join(
                CreditNoteInvoice, CreditNoteInvoice.invoice_id == Invoices.invoice_id
            )
            .join(
                CreditNote,
                (CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id)
                & (CreditNote.object_status_id == NotasDeCredito.CANCELADO.value),
            )
        )

        union_subquery = payment_invoice.union_all(credit_note_invoice).subquery()

        final_query = (
            select(union_subquery, Customers)
            .distinct()
            .join(Customers, Customers.customer_id == union_subquery.c.customer_id)
            .where(
                union_subquery.c.object_status_id.in_(
                    [
                        Facturas.PAGADA.value,
                        Facturas.PAGADA_PARCIALMENTE.value,
                        Facturas.PENDIENTE_DE_PAGO.value,
                    ]
                )
            )
        )
        return [
            item._asdict()
            for item in self.session_manager.session.execute(final_query).all()
        ]


class InvoiceFixDataRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.session_manager = session

    def update_by_postmark(self, data, user):
        query = select(InvoiceFixData).where(
            InvoiceFixData.invoice_fixed_data_id
            == data.InvoiceFixData.invoice_fixed_data_id
        )
        updated_data = self.session_manager.session.exec(query).one()

        updated_data.formatted_folio = data.InvoiceFixData.formatted_folio

        self.session_manager.session.add(data.InvoiceFixData)
        self.session_manager.session.commit()
        self.session_manager.session.refresh(data.InvoiceFixData)


class InvoiceBalanceRepository:

    def __init__(self, session) -> None:
        self.session_manager = session

    def calc_invoice_balance(self, invoice_id):
        balance = 0
        subtotal_payment = 0
        subtotal_relationship = 0
        try:

            credit_note_related = select(
                func.coalesce(func.sum(CreditNoteInvoice.subtotal_related), 0).label(
                    "credit_note_related"
                ),
            ).where(CreditNoteInvoice.invoice_id == invoice_id)

            credit_note_related = self.session_manager.exec(
                credit_note_related
            ).one_or_none()

            payment_invoice_related = select(PaymentInvoice).where(
                PaymentInvoice.invoice_id == invoice_id
            )

            payment_invoice_related = self.session_manager.exec(
                payment_invoice_related
            ).all()

            subtotal_invoice = select(func.coalesce(Invoices.subtotal, 0)).where(
                Invoices.invoice_id == invoice_id
            )

            subtotal_invoice = self.session_manager.exec(subtotal_invoice).one_or_none()
            subtotal_payment = 0

            if payment_invoice_related:

                for payment_invoice in payment_invoice_related:

                    subtotal_relationship = round(
                        (
                            payment_invoice.amount_related
                            + payment_invoice.financial_expense
                        ),
                        2,
                    )

                    query = select(cat_conversion_type).where(
                        cat_conversion_type.cat_conversion_type_id
                        == payment_invoice.cat_conversion_type_id
                    )
                    conversion_type = self.session_manager.exec(query).one_or_none()

                    if conversion_type:
                        match conversion_type.operation:
                            case "*":
                                subtotal_relationship = round(
                                    subtotal_relationship
                                    / float(payment_invoice.exchange_rate),
                                    2,
                                )
                            case "/":
                                subtotal_relationship = round(
                                    subtotal_relationship
                                    * float(payment_invoice.exchange_rate),
                                    2,
                                )
                            case _:
                                subtotal_relationship = subtotal_relationship

                    subtotal_payment += subtotal_relationship

            balance = round(
                float(subtotal_invoice)
                - (float(subtotal_payment) + float(credit_note_related)),
                2,
            )

            return balance, subtotal_invoice
        except Exception as e:
            logging.error(f"get_relationship_payment_invoice_detail: {e}")
            return Err(ErrorMessage.INVOICE_BALANCE_NOT_FOUND.value)
        
    def get_data_invoice(self, invoice_id, created_at, cat_moneda_sat_id):
        balance = 0
        subtotal_payment = 0
        subtotal_relationship = 0
        credit_note_related = select(
            func.coalesce(func.sum(CreditNoteInvoice.subtotal_related), 0).label(
                "credit_note_related"
            ),
        ).where(CreditNoteInvoice.invoice_id == invoice_id)
        
        credit_note_related = self.session_manager.exec(
            credit_note_related
        ).one_or_none()
        
        payment_invoice_related = select(PaymentInvoice).where(
                PaymentInvoice.invoice_id == invoice_id,
                PaymentInvoice.created_at <= created_at
            )
        
        payment_invoice_related = self.session_manager.exec(
            payment_invoice_related
        ).all()

        # payment_invoice_related = select(PaymentInvoice).where(
        #     PaymentInvoice.invoice_id == invoice_id
        # )

        subtotal_invoice = select(func.coalesce(Invoices.subtotal, 0)).where(
            Invoices.invoice_id == invoice_id
        )
        
        name_cat_moneda_sat = select(CatMonedaSat.name).where(          
            CatMonedaSat.cat_moneda_sat_id == cat_moneda_sat_id
        )
        
        name_cat_moneda_sat = self.session_manager.exec(name_cat_moneda_sat).one_or_none()
        
        iva_invoice = (
            select(CatTaxes.tax_percentage)
            .select_from(Invoices)
            .join(CatTaxes, CatTaxes.cat_tax_id == Invoices.iva_cat_taxes_id)
            .where(Invoices.invoice_id == invoice_id)
        )
        
        iva_invoice = self.session_manager.exec(iva_invoice).one_or_none()
        
        invoice_data = (
            select(
                Invoices,
                Customers.name.label("customer_name"),
                InvoiceFixData.formatted_folio.label("formatted_folio"),
                Invoices.date_invoice.label("date_invoice"),
                Invoices.subtotal.label("subtotal")
            )
            .select_from(Invoices)
            .join(Customers, Customers.customer_id == Invoices.customer_id)
            .join(Company, Company.company_id == Invoices.company_id)
            .join(CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == cat_moneda_sat_id, isouter=True)
            .join(InvoiceFixData, InvoiceFixData.invoice_id == Invoices.invoice_id)
            .where(Invoices.invoice_id == invoice_id)
        )

        invoice_data = self.session_manager.exec(invoice_data).one_or_none()

        subtotal_invoice = self.session_manager.exec(subtotal_invoice).one_or_none()
        subtotal_payment = 0

        if payment_invoice_related:

            for payment_invoice in payment_invoice_related:

                subtotal_relationship = round(
                    (
                        payment_invoice.amount_related
                        + payment_invoice.financial_expense
                    ),
                    2,
                )

                query = select(cat_conversion_type).where(
                    cat_conversion_type.cat_conversion_type_id
                    == payment_invoice.cat_conversion_type_id
                )
                conversion_type = self.session_manager.exec(query).one_or_none()

                if conversion_type:
                    match conversion_type.operation:
                        case "*":
                            subtotal_relationship = round(
                                subtotal_relationship
                                / float(payment_invoice.exchange_rate),
                                2,
                            )
                        case "/":
                            subtotal_relationship = round(
                                subtotal_relationship
                                * float(payment_invoice.exchange_rate),
                                2,
                            )
                        case _:
                            subtotal_relationship = subtotal_relationship

                subtotal_payment += subtotal_relationship

        balance = round(
            float(subtotal_invoice)
            - (float(subtotal_payment) + float(credit_note_related)),
            2,
        )
        
        iva_balance = (iva_invoice * float(balance)) / 100
        
        total_balance = float(balance) + float(iva_balance)
        
        data_fotmat = {
            "balance": balance,
            "subtotal_invoice": subtotal_invoice,
            "name_cat_moneda_sat": name_cat_moneda_sat,
            "iva_balance": iva_balance,
            "total_balance": total_balance,
            "iva_invoice": iva_invoice,
            "customer_name": invoice_data.customer_name,
            "formatted_folio": invoice_data.formatted_folio,
            "date_invoice": invoice_data.date_invoice,
            "subtotal": invoice_data.subtotal
        }

        return data_fotmat
        
class FilteredInvoiceRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def get_invoices_by_company_client_year(self, filter: FilterInvoicesByCompanyClientYear):
        if not (filter.company_id and filter.customer_id and filter.year):
           return []
        
        stmt = select(Invoices).where(True)
    
        if filter.subsidiary_id:
            stmt = stmt.where(Invoices.subsidiary_id == filter.subsidiary_id)
        if filter.company_id:
            stmt = stmt.where(Invoices.company_id == filter.company_id)
        if filter.customer_id:
            stmt = stmt.where(Invoices.customer_id == filter.customer_id)
        if filter.invoice_id:
            stmt = stmt.where(Invoices.invoice_id == filter.invoice_id)
        if filter.year:
            stmt = stmt.where(extract('year', Invoices.date_invoice) == filter.year)

        results = self.session_manager.session.exec(stmt).all()

        stmt2 = select(InvoiceFixData).where(True)
        updated_data = self.session_manager.session.exec(stmt2).all()

        invoice_fix_data_dict = {fix_data.invoice_id: fix_data.formatted_folio for fix_data in updated_data}

        formatted_results = [
            {
                "invoice_id": result.invoice_id,
                "folio": invoice_fix_data_dict[result.invoice_id], 
                "customer_id": result.customer_id,
                "company_id": result.company_id,
                "subsidiary_id": result.subsidiary_id,
                "date_invoice": result.date_invoice,
                "cost_center": result.cost_center
            }
            for result in results
        ]
        return formatted_results
