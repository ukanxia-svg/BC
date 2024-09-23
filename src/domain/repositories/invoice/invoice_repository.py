import logging
import pendulum
from result import Err, Ok
from datetime import datetime
from sqlmodel import select, func
from sqlalchemy.orm import aliased
from sqlalchemy import Table, MetaData

from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.customers.customer_names import CustomerNames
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
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.promissory_note.invoice_promissory_note import (
    InvoicePromissoryNote,
)
from domain.entities.filter import (
    FilterInvoiceForCFDIRelationship,
    FilterPolicyByClassification,
)

logger = logging.getLogger(__name__)


class InvoiceRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def cancel_invoice(self, data, user):
        invoice_id = data.get("general_cancellation_data").get("invoice_uuid")

        query = select(ElectronicPostmark.uuid_postmark).where(ElectronicPostmark.cfdi_id == invoice_id)
        electronic_postmark = self.session_manager.session.exec(query).first()

        query = select(Invoices).where(Invoices.invoice_id == invoice_id)
        current_invoice = self.session_manager.session.exec(query).one()

        current_invoice.object_status_id = Facturas.ENV_CANCELACION.value
        current_invoice.cat_motivocancelacion_sat_id = data.get("interfactura_cancellation_data").get("cancellation_reason_id")
        current_invoice.cancellation_user = user
        current_invoice.date_cancel = pendulum.now(tz=TZ)
        current_invoice.cancellation_reason = data.get("interfactura_cancellation_data").get("cancellation_comments")

        query = select(CatMotivocancelacionSat).where(
            CatMotivocancelacionSat.cat_motivocancelacion_sat_id
            == data["interfactura_cancellation_data"]["cancellation_reason_id"]
        )
        cat_motivo_cancelacion = self.session_manager.session.exec(query).one()

        return {
            "uuid_postmark": electronic_postmark,
            "cat_motivo_cancelacion": cat_motivo_cancelacion.motivocancelacion_sat
        }
    
    def check_invoice_usage(self, invoice_id):
        query = select(
            Invoices.object_status_id
        ).where(
            Invoices.invoice_id == invoice_id
        )
        current_invoice = self.session_manager.session.exec(query).first()
        
        query = select(
            CreditNoteInvoice
        ).where(
            CreditNoteInvoice.invoice_id == invoice_id
        )
        appears_in_credit_notes = self.session_manager.session.exec(query).all()

        query = select(
            PaymentInvoice
        ).where(
            PaymentInvoice.invoice_id == invoice_id
        )
        appears_in_payments = self.session_manager.session.exec(query).all()

        return Ok(str(current_invoice) == Facturas.PENDIENTE_DE_PAGO.value and len(appears_in_credit_notes)<1 and len(appears_in_payments)<1)
            
    def insert(self, data_entity):
            self.session_manager.session.add(data_entity)

    def get_invoice_detail_by_invoice_id(self, invoice_id):
        try:
            query = (
                select(
                    # Datos de la factura
                    Invoices.invoice_id,
                    Invoices.date_invoice,
                    Invoices.iva_amount,
                    Invoices.iva_amount_withheld,
                    Invoices.ieps_amount,
                    Invoices.exchange_rate,
                    Invoices.payment_condition,
                    CatPaymentInvoice.cat_payment_invoice_id,
                    Invoices.observations,
                    Invoices.folio,
                    Invoices.is_electronic,
                    Invoices.total,
                    Invoices.subtotal,
                    Invoices.cost_center,

                    # Datos del cliente (Customer)
                    Customers.customer_id,
                    CustomerAddress.customer_address_id,
                    CustomerNames.customer_name_id,
                    Customers.name.label("customer_name"),
                    Customers.short_name.label("customer_short_name"),
                    Customers.rfc,
                    CustomerAddress.street,
                    CustomerAddress.neighborhood,
                    CustomerAddress.outdoor_number,
                    Customers.zip_code,
                    Customers.regimen_fiscal,
                    Customers.cat_regimenfiscal_sat_id,
                    Customers.regimenfiscal_sat,
                    Customers.country,
                    Customers.state,
                    Customers.indoor_number,
                    Customers.municipality,
                    Customers.city,
                    Customers.cie_sap,
                    Customers.object_status_id.label("customer_object_status_id"),

                    # Datos de la moneda (cat_moneda_sat)
                    CatMonedaSat.cat_moneda_sat_id,
                    CatMonedaSat.c_moneda,
                    CatMonedaSat.long_name,
                    CatMonedaSat.name,
                    CatMonedaSat.short_name,
                    CatMonedaSat.created_at,
                    CatMonedaSat.updated_at,
                    CatMonedaSat.created_by,
                    CatMonedaSat.updated_by,
                    CatMonedaSat.object_status_id,

                         # Datos del UsoCFDI (cat_usocfdi_sat)
                    CatUsocfdiSat.cat_usocfdi_sat_id,
                    CatUsocfdiSat.usocfdi_sat,
                    CatUsocfdiSat.name.label("usocfdi_name"),
                    CatUsocfdiSat.short_name.label("usocfdi_short_name"),
                    CatUsocfdiSat.long_name.label("usocfdi_long_name"),
                    CatUsocfdiSat.created_at.label("usocfdi_created_at"),
                    CatUsocfdiSat.updated_at.label("usocfdi_updated_at"),
                    CatUsocfdiSat.created_by.label("usocfdi_created_by"),
                    CatUsocfdiSat.updated_by.label("usocfdi_updated_by"),
                    CatUsocfdiSat.object_status_id.label("usocfdi_object_status_id"),


                    # Otros datos
                    CatMetodoPagoSat.cat_metodopago_sat_id.label("metodo_pago"),
                    CatUsocfdiSat.cat_usocfdi_sat_id,
                    CatFormaPagoSat.cat_formapago_sat_id.label("forma_pago"),
                    InvoiceClassification.cat_invoice_type_id,
                    InvoiceClassification.cat_invoice_subcategory_id,
                    InvoiceClassification.cat_invoice_operation_class_id,

                    # Datos del concepto
                    InvoiceDetails.invoice_detail_id,
                    InvoiceDetails.quantity,
                    InvoiceDetails.unit_price,
                    InvoiceDetails.discount,
                    InvoiceDetails.description,

                    # Join con CatClaveUnidadSat para obtener la descripción de la unidad
                    CatClaveunidadSat.cat_claveunidad_sat_id,
                    CatClaveunidadSat.claveunidad_sat,
                    CatClaveunidadSat.description.label("unidad_description"),
                    CatClaveunidadSat.created_at.label("unidad_created_at"),
                    CatClaveunidadSat.updated_at.label("unidad_updated_at"),
                    CatClaveunidadSat.created_by.label("unidad_created_by"),
                    CatClaveunidadSat.updated_by.label("unidad_updated_by"),
                    CatClaveunidadSat.object_status_id.label("unidad_object_status_id"),

                    # Join con CatProductoServicio para obtener la descripción del producto o servicio
                    CatProductosServiciosSat.cat_producto_servicio,
                    CatProductosServiciosSat.descripcion.label("producto_servicio_description"),
                    CatTaxes.cat_tax_id
                    
                )
                .join(InvoiceDetails, InvoiceDetails.invoice_id == Invoices.invoice_id)
                .join(CatMonedaSat, Invoices.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id, isouter=True)
                .join(CatMetodoPagoSat, Invoices.cat_metodopago_sat_id == CatMetodoPagoSat.cat_metodopago_sat_id, isouter=True)
                .join(CatFormaPagoSat, Invoices.cat_formapago_sat_id == CatFormaPagoSat.cat_formapago_sat_id, isouter=True)
                .join(CatClaveunidadSat, InvoiceDetails.cat_claveunidad_sat_id == CatClaveunidadSat.cat_claveunidad_sat_id, isouter=True)
                .join(CatProductosServiciosSat, InvoiceDetails.cat_producto_servicio_id == CatProductosServiciosSat.cat_producto_servicio_id, isouter=True)
                .join(CatTaxes, Invoices.iva_cat_taxes_id == CatTaxes.cat_tax_id, isouter=True)
                .join(InvoiceClassification, Invoices.invoice_id == InvoiceClassification.invoice_id, isouter=True)
                .join(Customers, Invoices.customer_id == Customers.customer_id, isouter=True) 
                .join(CustomerNames, CustomerAddress.customer_name_id == CustomerNames.customer_name_id, isouter=True)
                .where(Invoices.invoice_id == invoice_id)
            )

            results = self.session.session.execute(query).fetchall()

            invoices_dict = {}

            for row in results:
                current_invoice_id = row[0]

                if current_invoice_id not in invoices_dict:
                    invoices_dict[current_invoice_id] = {
                        "invoice_id": current_invoice_id,
                        "date_invoice": row[1],
                        "iva_amount": row[2],
                        "iva_amount_withheld": row[3],
                        "ieps_amount": row[4],
                        "exchange_rate": row[5],
                        "payment_condition": row[6],
                        "cat_payment_invoice_id": row[7],
                        "observations": row[8],
                        "folio": row[9],
                        "is_electronic": row[10],
                        "total": row[11],
                        "subtotal": row[12],
                        "cost_center": row[13],
                         # Datos del cliente (Customer)
                        "Customer": {
                            "customer_id": row[45],
                            "customer_address_id": row[46],
                            "customer_name_id": row[47],
                            "name": row[48],
                            "short_name": row[49],
                            "rfc": row[50],
                            "street": row[51],
                            "neighborhood": row[52],
                            "outdoor_number": row[53],
                            "zip_code": row[54],
                            "regimen_fiscal": row[55],
                            "cat_regimenfiscal_sat_id": row[56],
                            "regimenfiscal_sat": row[57],
                            "country": row[58],
                            "state": row[59],
                            "indoor_number": row[60],
                            "municipality": row[61],
                            "city": row[62],
                            "cie_sap": row[63],
                            "object_status_id": row[64]
                        },

                        # Datos de la moneda (cat_moneda_sat)
                        "cat_moneda_sat": {
                            "cat_moneda_sat_id": row[14],
                            "c_moneda": row[15],
                            "long_name": row[16],
                            "name": row[17],
                            "short_name": row[18],
                            "created_at": row[19],
                            "updated_at": row[20],
                            "created_by": row[21],
                            "updated_by": row[22],
                            "object_status_id": row[23]
                        },

                        # Método y forma de pago
                        "metodo_pago": row[24],
                        "forma_pago": row[25],
                        "cat_invoice_type_id": row[26],
                        "cat_invoice_subcategory_id": row[27],
                        "cat_invoice_operation_class_id": row[28],
                        "cat_tax_id": row[44], 
                        "concepts": []
                    }

                concept_exists = any(
                    concept["invoice_detail_id"] == row[29] for concept in invoices_dict[current_invoice_id]["concepts"]
                )

                if not concept_exists:
                    invoices_dict[current_invoice_id]["concepts"].append({
                        "invoice_detail_id": row[29],
                        "quantity": row[30],
                        "unit_price": row[31],
                        "discount": row[32],
                        "description": row[33],
                        "producto_servicio": row[34],
                        "producto_servicio_description": row[35],
                        "unitMeasure": {
                            "cat_claveunidad_sat_id": row[36],
                            "claveunidad_sat": row[37],
                            "description": row[38],
                            "created_at": row[39],
                            "updated_at": row[40],
                            "created_by": row[41],
                            "updated_by": row[42],
                            "object_status_id": row[43]
                        }
                    })

            formatted_results = list(invoices_dict.values())

            return formatted_results

        except Exception as e:
            logger.error(f"Error fetching invoice details for invoice_id {invoice_id}: {str(e)}")
            return {"error": f"Unexpected error while fetching invoice details: {str(e)}"}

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
                Contract.name.label("contract_name"),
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
                ElectronicPostmark.document_name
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
            .join(CustomerNames, InvoiceFixData.customer_name_id == CustomerNames.customer_name_id)
            .join(ContractsInvoice, ContractsInvoice.invoice_id == Invoices.invoice_id, isouter=True)
            .join(Contract, Contract.contract_id == ContractsInvoice.contract_id, isouter=True)
            .join(
                ElectronicPostmark,
                Invoices.invoice_id == ElectronicPostmark.cfdi_id,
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
            query = query.where(func.date(Invoices.date_invoice).between(date_init, date_end))
        if filters.folio_invoice_init and filters.folio_invoice_end:
            query = query.where(
                Invoices.folio.between(
                    filters.folio_invoice_init, filters.folio_invoice_end
                )
            )
        if filters.amount_init and filters.amount_end:
            query = query.where(
                Invoices.total.between(filters.amount_init, filters.amount_end)
            )

        pagination = PaginationTest(
            session=self.session.session,
            query=query,
            page=int(filters.page),
            per_page=int(filters.max_rows),
        )

        return {
            "total_records": pagination.total_records,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total_pages": pagination.total_pages,
            "next_page": pagination.next_page,
            "prev_page": pagination.prev_page,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
            "data": pagination.items,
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
                if balance > 0:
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
                Customers, Invoices.customer_id == Customers.customer_id, isouter=True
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

        for invoice in results:
            invoice["date_invoice"] = invoice["date_invoice"].strftime("%d-%m-%Y")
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

    def invoice_update_by_postmark(self, cfdi_id, postmark_date, folio, user):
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
                invoice_instance.date_invoice = postmark_date
                invoice_instance.folio = folio
                invoice_instance.updated_at = pendulum.now(tz=TZ)
                invoice_instance.updated_by = user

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
        total_payment = 0
        total_relationship = 0
        try:

            credit_note_related = select(
                func.coalesce(func.sum(CreditNoteInvoice.total_related), 0).label(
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

            total_invoice = select(func.coalesce(Invoices.total, 0)).where(
                Invoices.invoice_id == invoice_id
            )

            total_invoice = self.session_manager.exec(total_invoice).one_or_none()
            total_payment = 0

            if payment_invoice_related:

                for payment_invoice in payment_invoice_related:

                    total_relationship = round(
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
                                total_relationship = round(
                                    total_relationship
                                    / float(payment_invoice.exchange_rate),
                                    2,
                                )
                            case "/":
                                total_relationship = round(
                                    total_relationship
                                    * float(payment_invoice.exchange_rate),
                                    2,
                                )
                            case _:
                                total_relationship = total_relationship

                    total_payment += total_relationship

            balance = round(
                float(total_invoice)
                - (float(total_payment) + float(credit_note_related)),
                2,
            )

            return balance, total_invoice
        except Exception as e:
            logging.error(f"get_relationship_payment_invoice_detail: {e}")
            return Err(ErrorMessage.INVOICE_BALANCE_NOT_FOUND.value)


class InvoiceExternalsData:
    def __init__(self, mongo_client) -> None:
        self.mongo_client = mongo_client

    def add_invoice_externals_data(self, collection_name, data):
        self.mongo_client.insert_document(collection_name, data)