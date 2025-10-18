from decimal import Decimal
import logging
import pendulum
from result import Err, Ok
from datetime import datetime
from sqlalchemy import update
from sqlmodel import and_, select, func, String, literal, extract, case, MetaData
from sqlalchemy.orm import aliased, selectinload
from domain.entities.customers.customer_address import CustomerAddress
from sqlalchemy import Table, MetaData, case, cast, String, extract, literal, update
from domain.entities.addendas.addendas import RegistersAddendasDetails, RegistersAddendasHeaders
from domain.entities.customers.shared_customers import SharedCustomers
from domain.entities.catalogs.business_areas import BusinessAreas
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoice_operation_class import (
    CatInvoiceOperationClass,
)
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_sansa_airplanes import CatSansaAirplanes
from domain.entities.catalogs.cat_sansa_destinities import CatSansaDestinities
from domain.entities.catalogs.cat_sansa_passengers import CatSansaPassengers
from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.entities.catalogs.cat_sansa_tripulations import CatSansaTripulations
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.invoice.flight_plan import FlightPlan
from domain.utils.responses import PaginationTest
from domain.utils.rounder import to_decimal_with_two_places
from infrastructure.session_manager import SessionManager

from ..base_repository import BaseRepository
from domain.entities.filter import FilterBilling, FilterBillingCreditNotes
from domain.entities.models import PaymentInvoice
from domain.entities.credit.credit import CreditNote
from domain.entities.companies.company import Company
from domain.utils.constants import TZ, CatTipoRelacionSat
from domain.entities.invoice.invoices import Invoices
from domain.utils.response_message import ErrorMessage
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.contracts.contracts import Contract
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.customers.customers import Customers
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.entities.catalogs.cat_status import CatStatus
from domain.strategies.invoice_strategy import InvoiceStrategy
from domain.repositories.credit.credit import CreditNoteInvoice
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.billing_policy_setup import PolicySetup
from domain.utils.query_builder import QueryBuilder, apply_strategies
from domain.entities.contracts.contracts_invoice import ContractsInvoice
from domain.utils.status_enums import Facturas, Generico, NotasDeCredito, StatusClient
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.catalogs.cat_conversion_type import cat_conversion_type
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_productos_servicios_sat import (
    CatProductosServiciosSat,
)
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
from domain.entities.credit.credit import CfdisRelationship, CreditNoteFixedData
from domain.entities.filter import (
    FilterInvoiceForCFDIRelationship,
    FilterPolicyByClassification,
)
from domain.entities.filter import FilterInvoicesByCompanyClientYear
from typing import List

from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.invoice.invoices import Invoices
from domain.entities.invoice.invoice_request import InvoiceRequest
from domain.entities.customers.shared_customers import SharedCustomers
from domain.entities.invoice.receivable_classes import ReceivableClasses
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.catalogs.cat_documents_type import GeneralDocument

logger = logging.getLogger(__name__)


class  InvoiceRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def get_invoice_status(self, invoice_id):
        query = select(Invoices.object_status_id).where(
            Invoices.invoice_id == invoice_id
        )
        results = self.session_manager.session.exec(query).first()
        
        if results is None:
            return None
        else:
            return results
    
    def delete_invoice_relationships(self, invoice_id):
        query = select(ContractsInvoice).where(
            ContractsInvoice.invoice_id == invoice_id
        )
        results = self.session_manager.session.exec(query).all()

        for result in results:
            self.session_manager.session.delete(result)

    def force_cancel_invoice(self, data, user):
        invoice_id = data.get("general_cancellation_data").get("document_uuid")

        query = select(Invoices).where(Invoices.invoice_id == invoice_id)
        current_invoice = self.session_manager.session.exec(query).one()

        current_invoice.cancellation_user = user
        current_invoice.date_cancel = pendulum.now(tz=TZ)
        current_invoice.cat_reasons_cancellation_id = data.get(
            "interfactura_cancellation_data"
        ).get("cancellation_reason_uuid")
        current_invoice.reason_cancellation_forced = data.get(
            "interfactura_cancellation_data"
        ).get("cancellation_comments")
        current_invoice.object_status_id = Facturas.CANCELADO.value

    def check_invoice_status(self, invoice):
        is_pending_payment = str(invoice.object_status_id) == Facturas.PENDIENTE_DE_PAGO.value
        is_uncollectible = invoice.receivable_class_id if is_pending_payment else None

        res = {
            "is_cancellable": is_pending_payment and invoice.is_stamped,
            "is_forced_cancellable": is_pending_payment or str(invoice.object_status_id) == Facturas.ENV_CANCELACION.value or invoice.stamped_error,
            "is_uncollectible": is_uncollectible
        }
        return Ok(res)


    def check_invoice_usage(self, invoice_id):
        query = select(Invoices).where(
            Invoices.invoice_id == invoice_id
        )
        current_invoice = self.session_manager.session.exec(query).first()

        query = select(CreditNoteInvoice).where(
            CreditNoteInvoice.invoice_id == invoice_id
        )
        appears_in_credit_notes = self.session_manager.session.exec(query).all()

        query = select(PaymentInvoice).where(PaymentInvoice.invoice_id == invoice_id)
        appears_in_payments = self.session_manager.session.exec(query).all()

        query = (
            select(InvoiceFixData)
            .where(InvoiceFixData.invoice_id == invoice_id)
            .where(InvoiceFixData.formatted_folio != None)
        )
        is_stamped = self.session_manager.session.exec(query).all()

        query = (
            select(ElectronicPostmark)
            .where(ElectronicPostmark.cfdi_id == invoice_id)
            .where(ElectronicPostmark.operation_type == "ALTA")
            .where(ElectronicPostmark.error != None)
            .where(ElectronicPostmark.uuid_postmark == None)
        )
        stamped_error = self.session_manager.session.exec(query).all()

        # Determinar las condiciones para cancelar o forzar cancelación
        is_pending_payment = str(current_invoice.object_status_id) == Facturas.PENDIENTE_DE_PAGO.value
        no_credit_notes = len(appears_in_credit_notes) == 0
        no_payments = len(appears_in_payments) == 0
        has_stamp = len(is_stamped) > 0
        has_error = len(stamped_error) > 0
        is_uncollectible = current_invoice.receivable_class_id if(is_pending_payment) else None
        
        res = {
            "is_cancellable": is_pending_payment
            and no_credit_notes
            and no_payments
            and has_stamp,
            "is_forced_cancellable": is_pending_payment
            or str(current_invoice.object_status_id) == Facturas.ENV_CANCELACION.value
            or has_error,
            "is_uncollectible": is_uncollectible
        }

        return Ok(res)
    
    def get_all_invoice_services(self, process_type):
        process_data= self.session.session.exec(
            select(InvoiceRequest).where(InvoiceRequest.process_type == process_type)
        ).all()
        invoice_ids = list({item.invoice_id for item in process_data if item.invoice_id})
        if not invoice_ids:
            return []
        return invoice_ids


    def insert(self, data_entity):
        self.session_manager.session.add(data_entity)

    def get_invoice_detail_by_invoice_id(self, invoice_id):
        # Crea alias para la tabla CatTaxes para cada tipo de impuesto
        IepsTax = aliased(CatTaxes)  # Alias para los impuestos IEPS
        WithheldIvaTax = aliased(CatTaxes)  # Alias para los impuestos de IVA retenido
        CatRegimenfiscalSatCuentaTerceros = aliased(CatRegimenfiscalSat)  # Alias para los regímenes fiscales de cuenta de terceros
        CatRegimenfiscalSatCompany = aliased(CatRegimenfiscalSat)  # Alias para los regímenes fiscales de la compañía

        try:
            query = (
                select(
                    func.json_build_object(
                        "invoice_id", Invoices.invoice_id,
                        "total", Invoices.total,
                        "subtotal", Invoices.subtotal,
                        "iva_amount", Invoices.iva_amount,
                        "iva_amount_withheld", Invoices.iva_amount_withheld,
                        "ieps_amount", Invoices.ieps_amount,
                        "amount_retained", Invoices.amount_retained,
                        "type_retained", Invoices.type_retained,
                        "exchange_rate", Invoices.exchange_rate,
                        "payment_condition", Invoices.payment_condition,
                        "observations", Invoices.observations,
                        "folio", Invoices.folio,
                        "is_electronic", Invoices.is_electronic,
                        "cost_center", Invoices.cost_center,
                        "requesting_user", Invoices.requesting_user,
                        "discount", Invoices.discount,
                        "date_invoice", Invoices.date_invoice,
                        "date_create", Invoices.date_create,
                        "date_upgrade", Invoices.date_upgrade,
                        "date_maturity", Invoices.date_maturity,
                        "date_block_customer", Invoices.date_block_customer,
                        "date_printed", Invoices.date_printed,
                        "is_printed", Invoices.is_printed,
                        "cancellation_user", Invoices.cancellation_user,
                        "date_cancel", Invoices.date_cancel,
                        "cancellation_reason", Invoices.cancellation_reason,
                        "reason_cancellation_forced", Invoices.reason_cancellation_forced,
                        "serial_number", Invoices.serial_number,
                        # Datos de conceptos en array
                        "invoice_details", func.json_agg(
                            func.json_build_object(
                            "invoice_detail_id", InvoiceDetails.invoice_detail_id,
                            "quantity", InvoiceDetails.quantity,
                            "unit_price", InvoiceDetails.unit_price,
                            "subtotal", InvoiceDetails.subtotal,
                            "total", InvoiceDetails.total,
                            "description", InvoiceDetails.description,
                            "iva_amount", InvoiceDetails.iva_amount,
                            "ieps_amount", InvoiceDetails.ieps_amount,
                            "iva_amount_withheld", InvoiceDetails.iva_amount_withheld,
                            "cuenta_predial_numero", InvoiceDetails.cuenta_predial_numero,
                            "objeto_impuesto", InvoiceDetails.objeto_impuesto,
                            "discount", InvoiceDetails.discount,
                            "numero_identificacion", InvoiceDetails.numero_identificacion,
                            "cost_center", InvoiceDetails.cost_center,
                            "local_tax_fee", InvoiceDetails.local_tax_fee,
                            "local_tax_withheld", InvoiceDetails.local_tax_withheld,
                            "local_tax_factor", InvoiceDetails.local_tax_factor,

                            # Información adicional de cat_claveunidad_sat
                            "cat_clave_unidad", func.json_build_object(
                                "cat_claveunidad_sat_id", CatClaveunidadSat.cat_claveunidad_sat_id,
                                "claveunidad_sat", CatClaveunidadSat.claveunidad_sat,
                                "description", CatClaveunidadSat.description,
                            ),

                            # Información adicional de cat_productos_servicios_sat a nivel de concepto
                            "cat_producto_servicio", func.json_build_object(
                                "cat_producto_servicio_id", CatProductosServiciosSat.cat_producto_servicio_id,
                                "cat_producto_servicio", CatProductosServiciosSat.cat_producto_servicio,
                                "descripcion", CatProductosServiciosSat.descripcion,
                                "iva_trasladado", CatProductosServiciosSat.iva_trasladado,
                                "ieps_trasladado", CatProductosServiciosSat.ieps_trasladado,
                                "palabras_similares", CatProductosServiciosSat.palabras_similares,
                            ),

                            # Información adicional de cat_taxes ieps a nivel de concepto
                            "ieps", func.json_build_object(
                                "cat_tax_id", InvoiceDetails.ieps_cat_taxes_id,
                                "cat_type_tax_id", IepsTax.cat_type_tax_id,
                                "name", IepsTax.name,
                                "tax_number", IepsTax.tax_number,
                                "tax_percentage", IepsTax.tax_percentage,
                                "short_name", IepsTax.short_name,
                                "long_name", IepsTax.long_name,
                                "objeto_impuesto", IepsTax.objeto_impuesto,
                            ),

                            # Información adicional de cat_taxes iva retenido a nivel de concepto
                            "withheld_iva", func.json_build_object(
                                "cat_tax_id", InvoiceDetails.withheld_iva_cat_taxes_id,
                                "cat_type_tax_id", WithheldIvaTax.cat_type_tax_id,
                                "name", WithheldIvaTax.name,
                                "tax_number", WithheldIvaTax.tax_number,
                                "tax_percentage", WithheldIvaTax.tax_percentage,
                                "short_name", WithheldIvaTax.short_name,
                                "long_name", WithheldIvaTax.long_name,
                                "objeto_impuesto", WithheldIvaTax.objeto_impuesto,
                            ),

                            # Información Cuenta Terceros
                            "cuenta_terceros", func.json_build_object(
                                "invoice_cuenta_terceros_id", InvoiceCuentaTerceros.invoice_cuenta_terceros_id,
                                "cuenta_terceros_rfc", InvoiceCuentaTerceros.rfc,
                                "cuenta_terceros_name", InvoiceCuentaTerceros.name,
                                "cuenta_terceros_address", InvoiceCuentaTerceros.address,
                                "cuenta_terceros_cp", InvoiceCuentaTerceros.cp,
                                # Información del régimen fiscal
                                "regimen_fiscal", func.json_build_object(
                                    "cat_regimenfiscal_sat_id", CatRegimenfiscalSatCuentaTerceros.cat_regimenfiscal_sat_id,
                                    "regimenfiscal_sat", CatRegimenfiscalSatCuentaTerceros.regimenfiscal_sat,
                                    "short_name", CatRegimenfiscalSatCuentaTerceros.short_name,
                                    "name", CatRegimenfiscalSatCuentaTerceros.name,
                                    "long_name", CatRegimenfiscalSatCuentaTerceros.long_name,
                                    ),
                            ),

                            # Información plan de vuelo
                            "flight_plan", func.json_build_object(
                                "flight_plan_id", FlightPlan.flight_plan_id,
                                "flight_plan_number", FlightPlan.flight_date,
                                "flight_plan_date", FlightPlan.arrival_hour,
                                "flight_plan_time", FlightPlan.checkin_hour,
                                "flight_plan_origin", FlightPlan.await_time,
                                "flight_plan_destination", FlightPlan.baggage_pieces,
                                "flight_plan_passenger", FlightPlan.baggage_kg,
                                "flight_plan_rate", FlightPlan.overnight,
                                "cat_sansa_airplane", func.json_build_object(
                                    "cat_sansa_airplane_id", FlightPlan.cat_sansa_airplane_id,
                                    "name", CatSansaAirplanes.name,
                                    "register", CatSansaAirplanes.register,
                                    "fitted_maximum", CatSansaAirplanes.fitted_maximum,
                                    "cost_center", CatSansaAirplanes.cost_center,

                                ),
                                "cat_sansa_tripulation", func.json_build_object(
                                    "cat_sansa_tripulation_id", FlightPlan.cat_sansa_tripulation_id,
                                    "name", CatSansaTripulations.name,
                                    "short_name", CatSansaTripulations.short_name,                                    
                                ),
                                "cat_sansa_passenger", func.json_build_object(
                                    "cat_sansa_passenger_id", FlightPlan.cat_sansa_passenger_id,
                                    "name", CatSansaPassengers.name,
                                    "short_name", CatSansaPassengers.short_name,
                                    "long_name", CatSansaPassengers.long_name,
                                    "cost_center", CatSansaPassengers.cost_center,
                                ),
                                "cat_sansa_rate", func.json_build_object(
                                    "cat_sansa_rate_id", FlightPlan.cat_sansa_rate_id,
                                    "name", CatSansaRates.name,
                                    "flight_hour", CatSansaRates.flight_hour,
                                    "hour_delay", CatSansaRates.hour_delay,
                                    "discount", CatSansaRates.discount,
                                    "luggage", CatSansaRates.luggage,
                                    "weight", CatSansaRates.weight,
                                    "overnight", CatSansaRates.overnight,
                                    
                                ),
                                "cat_sansa_destiny", func.json_build_object(
                                    "cat_sansa_destiny_id", FlightPlan.cat_sansa_destiny_id,
                                    "destiny_name", CatSansaDestinities.destiny_name,
                                    "destiny_code", CatSansaDestinities.destiny_code,
                                ),
                                "cat_sansa_origin", func.json_build_object(
                                    "cat_sansa_origin_id", FlightPlan.cat_sansa_origin_id,
                                    "origin_name", CatSansaDestinities.destiny_name,
                                    "origin_code", CatSansaDestinities.destiny_code,
                                )
                            ),
                        )
                        ).label("invoice_details"),  # Nombramos el array como "invoice_details"

                        # Información de Forma de Pago
                    "forma_pago", func.json_build_object(
                        "cat_formapago_sat_id", CatFormaPagoSat.cat_formapago_sat_id,
                        "formapago_sat", CatFormaPagoSat.formapago_sat,
                        "name", CatFormaPagoSat.name,
                        "short_name", CatFormaPagoSat.short_name,
                        "long_name", CatFormaPagoSat.long_name
                        ).label("forma_pago"),

                        # Información de Método de Pago
                    "metodo_pago", func.json_build_object(
                        "cat_metodopago_sat_id", CatMetodoPagoSat.cat_metodopago_sat_id,
                        "metodopago_sat", CatMetodoPagoSat.metodopago_sat,
                        "name", CatMetodoPagoSat.name,
                        "short_name", CatMetodoPagoSat.short_name,
                        "long_name", CatMetodoPagoSat.long_name
                    ).label("metodo_pago"),

                    # Información de Moneda
                    "moneda", func.json_build_object(
                        "cat_moneda_sat_id", CatMonedaSat.cat_moneda_sat_id,
                        "c_moneda", CatMonedaSat.c_moneda,
                        "name", CatMonedaSat.name,
                        "short_name", CatMonedaSat.short_name,
                        "long_name", CatMonedaSat.long_name
                    ).label("moneda"),

                    # Información de impuesto IVA
                    "iva", func.json_build_object(
                        "cat_tax_id", Invoices.iva_cat_taxes_id,
                        "cat_type_tax_id", CatTaxes.cat_type_tax_id,
                        "name", CatTaxes.name,
                        "tax_number", CatTaxes.tax_number,
                        "tax_percentage", CatTaxes.tax_percentage,
                        "short_name", CatTaxes.short_name,
                        "long_name", CatTaxes.long_name,
                        "objeto_impuesto", CatTaxes.objeto_impuesto,
                    ).label("iva"),

                    # Informacion de Business Area
                    "business_area", func.json_build_object(
                        "business_area_id", BusinessAreas.business_area_id,
                        "business_area_name", BusinessAreas.name,
                        "business_area_short_name", BusinessAreas.short_name,
                        "description", BusinessAreas.description
                    ).label("business_area"),

                    # Información de Fix Data
                    "fix_data", func.json_build_object(
                        "customer", func.json_build_object(
                            "customer_id", InvoiceFixData.customer_id,
                            "customer_name", CustomerNames.name,
                            "account_sap", InvoiceFixData.cie_sap,
                            "city", InvoiceFixData.borough,
                            "country", InvoiceFixData.country,
                            "state", InvoiceFixData.state,
                            "street", InvoiceFixData.street,
                            "neighborhood", InvoiceFixData.neighborhood,
                            "outdoor_number", InvoiceFixData.outdoor_number,
                            "indoor_number", InvoiceFixData.indoor_number,
                            "zip_code", InvoiceFixData.cp,
                            "rfc", InvoiceFixData.rfc,
                            "customer_name_id", InvoiceFixData.customer_name_id,
                            "customer_address_id", InvoiceFixData.customer_address_id,
                            "municipality", InvoiceFixData.locality,
                            "name", Customers.name,
                            "reference_key", SharedCustomers.reference_key,
                            "regimen_fiscal", CatRegimenfiscalSat.name,
                            "cat_regimenfiscal_sat_id", InvoiceFixData.cat_regimenfiscal_sat_id,
                            "regimenfiscal_sat", CatRegimenfiscalSat.regimenfiscal_sat,
                            "sat_key", InvoiceFixData.country_sat_key,
                            "short_name", InvoiceFixData.short_name,
                            "object_status_id", SharedCustomers.object_status_id
                        ),
                        "uso_cfdi", func.json_build_object(
                            "cat_usocfdi_sat_id", InvoiceFixData.cat_usocfdi_sat_id,
                            "name", CatUsocfdiSat.name,
                            "short_name", CatUsocfdiSat.short_name,
                            "long_name", CatUsocfdiSat.long_name,
                            "usocfdi_sat", CatUsocfdiSat.usocfdi_sat
                        ),
                        "name", InvoiceFixData.name,
                        "short_name", InvoiceFixData.short_name,
                        "domicilio", InvoiceFixData.domicilio,
                        "cp", InvoiceFixData.cp,
                        "state", InvoiceFixData.state,
                        "street", InvoiceFixData.street,
                        "neighborhood", InvoiceFixData.neighborhood,
                        "locality", InvoiceFixData.locality,
                        "borough", InvoiceFixData.borough,
                        "outdoor_number", InvoiceFixData.outdoor_number,
                        "indoor_number", InvoiceFixData.indoor_number,
                        "country", InvoiceFixData.country,
                        "usocfdi_sat", InvoiceFixData.usocfdi_sat,
                        "formatted_folio", InvoiceFixData.formatted_folio,
                        "country_sat_key", InvoiceFixData.country_sat_key,
                        "cie_sap", InvoiceFixData.cie_sap,
                        "customer_address_id", InvoiceFixData.customer_address_id,
                        "customer_id", InvoiceFixData.customer_id,
                        "rfc", InvoiceFixData.rfc,

                        # Información de customer names
                        "customer_names", func.json_build_object(
                            "customer_name_id", InvoiceFixData.customer_name_id,
                            "name", CustomerNames.name,
                            "rfc", CustomerNames.rfc
                        ),

                        # Información de cat_regimenfiscal_sat
                        "regimen_fiscal", func.json_build_object(
                            "cat_regimenfiscal_sat_id", InvoiceFixData.cat_regimenfiscal_sat_id,
                            "regimenfiscal_sat", CatRegimenfiscalSat.regimenfiscal_sat,
                            "short_name", CatRegimenfiscalSat.short_name,
                            "name", CatRegimenfiscalSat.name,
                            "long_name", CatRegimenfiscalSat.long_name
                        ).label("regimen_fiscal"),
                    ).label("fix_data"),

                    # Información de classification
                    "invoice_classification", func.json_build_object(
                        "invoice_classification_id", InvoiceClassification.invoice_classification_id,
                        "cat_payment_invoice", func.json_build_object(
                            "cat_payment_invoice_id", InvoiceClassification.cat_payment_invoice_id,
                            "name", CatPaymentInvoice.name,
                            "short_name", CatPaymentInvoice.short_name,
                            "long_name", CatPaymentInvoice.long_name
                        ).label("cat_payment_invoice"),
                        "cat_invoicing_types", func.json_build_object(
                            "cat_invoice_type_id", InvoiceClassification.cat_invoice_type_id,
                            "name", CatInvoicingTypes.name,
                            "short_name", CatInvoicingTypes.short_name, #short_name
                            "long_name", CatInvoicingTypes.long_name
                        ).label("cat_invoicing_types"),
                        "cat_invoice_subtypes", func.json_build_object(
                            "cat_invoice_subcategory_id", InvoiceClassification.cat_invoice_subcategory_id,
                            "name", CatInvoiceSubTypes.name,
                            "short_name", CatInvoiceSubTypes.short_name,
                            "long_name", CatInvoiceSubTypes.long_name
                        ).label("cat_invoice_subtypes"),
                        "cat_invoice_operation_class", func.json_build_object(
                            "cat_invoice_operation_class_id", InvoiceClassification.cat_invoice_operation_class_id,
                            "name", CatInvoiceOperationClass.name,
                            "short_name", CatInvoiceOperationClass.short_name,
                            "long_name", CatInvoiceOperationClass.long_name
                        ).label("cat_invoice_operation_class"),
                    ).label("invoice_classification"),

                    # Información de la compañía
                    "company", func.json_build_object(
                        "company_id", Invoices.company_id,
                        "name", Company.name,
                        "short_name", Company.short_name,
                        "regimenfiscal_sat", CatRegimenfiscalSatCompany.regimenfiscal_sat,
                        "cat_regimenfiscal_sat_id", Company.regimen_fiscal_id,
                        "ri", Company.ri,
                        "zip_code", Company.zip_code,
                        "society", Company.society,
                        "object_status_id", Company.object_status_id,
                        "issuing_company_id", Company.issuing_company_id,
                        "cat_serie", func.json_build_object(
                            "cat_serie_id", Invoices.cat_serie_id,
                            "name", CatSeries.name,
                            "short_name", CatSeries.short_name,
                            "long_name", CatSeries.long_name,
                            "sender_address_id", CatSeries.sender_address_id,
                            "is_electronic", CatSeries.is_electronic,
                        ).label("cat_serie"),
                    ).label("company"),
                ) 
                )
                .select_from(Invoices)
                .outerjoin(InvoiceDetails, Invoices.invoice_id == InvoiceDetails.invoice_id)
                .outerjoin(Company, Invoices.company_id == Company.company_id)
                .outerjoin(InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id)
                .outerjoin(Customers, InvoiceFixData.customer_id == Customers.customer_id)
                .outerjoin(SharedCustomers, InvoiceFixData.customer_id == SharedCustomers.customer_id)
                .outerjoin(CustomerNames, InvoiceFixData.customer_name_id == CustomerNames.customer_name_id)
                .outerjoin(InvoiceClassification, Invoices.invoice_id == InvoiceClassification.invoice_id)
                .outerjoin(CatInvoicingTypes, InvoiceClassification.cat_invoice_type_id == CatInvoicingTypes.cat_invoice_type_id)
                .outerjoin(CatPaymentInvoice, InvoiceClassification.cat_payment_invoice_id == CatPaymentInvoice.cat_payment_invoice_id)
                .outerjoin(CatInvoiceSubTypes, InvoiceClassification.cat_invoice_subcategory_id == CatInvoiceSubTypes.cat_invoice_subcategory_id)
                .outerjoin(CatUsocfdiSat, InvoiceFixData.cat_usocfdi_sat_id == CatUsocfdiSat.cat_usocfdi_sat_id)
                .outerjoin(CatRegimenfiscalSat, InvoiceFixData.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id)
                .outerjoin(CatClaveunidadSat, InvoiceDetails.cat_claveunidad_sat_id == CatClaveunidadSat.cat_claveunidad_sat_id)
                .outerjoin(CatProductosServiciosSat, InvoiceDetails.cat_producto_servicio_id == CatProductosServiciosSat.cat_producto_servicio_id)
                .outerjoin(CatMetodoPagoSat, Invoices.cat_metodopago_sat_id == CatMetodoPagoSat.cat_metodopago_sat_id)
                .outerjoin(CatMonedaSat, Invoices.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id)
                .outerjoin(CatTaxes, Invoices.iva_cat_taxes_id == CatTaxes.cat_tax_id)  # Join para impuestos IVA
                .outerjoin(BusinessAreas, Invoices.business_area_id == BusinessAreas.business_area_id)
                .outerjoin(CatSeries, Invoices.cat_serie_id == CatSeries.cat_serie_id)
                .outerjoin(CatRegimenfiscalSatCompany, Company.regimen_fiscal_id == CatRegimenfiscalSatCompany.cat_regimenfiscal_sat_id)
                .outerjoin(CatFormaPagoSat, Invoices.cat_formapago_sat_id == CatFormaPagoSat.cat_formapago_sat_id)
                .outerjoin(CatInvoiceOperationClass, InvoiceClassification.cat_invoice_operation_class_id == CatInvoiceOperationClass.cat_invoice_operation_class_id)
                .outerjoin(IepsTax, InvoiceDetails.ieps_cat_taxes_id == IepsTax.cat_tax_id)  # Outer join para impuestos IEPS
                .outerjoin(WithheldIvaTax, InvoiceDetails.withheld_iva_cat_taxes_id == WithheldIvaTax.cat_tax_id)  # Outer join para IVA retenido
                .outerjoin(InvoiceCuentaTerceros, InvoiceDetails.invoice_detail_id == InvoiceCuentaTerceros.invoice_detail_id)
                .outerjoin(CatRegimenfiscalSatCuentaTerceros, InvoiceCuentaTerceros.cat_regimenfiscal_sat_id == CatRegimenfiscalSatCuentaTerceros.cat_regimenfiscal_sat_id)
                .outerjoin(FlightPlan, InvoiceDetails.invoice_detail_id == FlightPlan.invoice_detail_id)  # Outer join con FlightPlan
                .outerjoin(CatSansaAirplanes, FlightPlan.cat_sansa_airplane_id == CatSansaAirplanes.cat_sansa_airplane_id)
                .outerjoin(CatSansaRates, FlightPlan.cat_sansa_rate_id == CatSansaRates.cat_sansa_rate_id)
                .outerjoin(CatSansaPassengers, FlightPlan.cat_sansa_passenger_id == CatSansaPassengers.cat_sansa_passenger_id)
                .outerjoin(CatSansaDestinities, FlightPlan.cat_sansa_destiny_id == CatSansaDestinities.cat_sansa_destiny_id)
                .outerjoin(CatSansaTripulations, FlightPlan.cat_sansa_tripulation_id == CatSansaTripulations.cat_sansa_tripulation_id)
                .where(Invoices.invoice_id == invoice_id) # Filtramos por ID de la factura
                .group_by(
                    Invoices.invoice_id,
                    InvoiceFixData.invoice_fixed_data_id,
                    CatFormaPagoSat.cat_formapago_sat_id,
                    CatMetodoPagoSat.cat_metodopago_sat_id,
                    CatMonedaSat.cat_moneda_sat_id,
                    CatTaxes.cat_tax_id,
                    BusinessAreas.business_area_id,
                    InvoiceClassification.invoice_classification_id,
                    CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
                    CatClaveunidadSat.cat_claveunidad_sat_id,
                    Company.company_id,
                    CustomerNames.customer_name_id,
                    CatPaymentInvoice.cat_payment_invoice_id,
                    CatInvoicingTypes.cat_invoice_type_id,
                    CatInvoiceSubTypes.cat_invoice_subcategory_id,
                    CatInvoiceOperationClass.cat_invoice_operation_class_id,
                    CatSeries.cat_serie_id,
                    CatUsocfdiSat.cat_usocfdi_sat_id,
                    SharedCustomers.shared_customer_id,
                    Customers.customer_id,
                    CatRegimenfiscalSatCompany.cat_regimenfiscal_sat_id,
                )
            )

            # Ejecutamos la consulta y obtenemos el primer resultado
            result = self.session.session.exec(query).first()

            return result

        except Exception as e:
            logger.error(f"Error fetching invoice details: {str(e)}")
            return {"error": f"Unexpected error: {str(e)}"}
 
    def get_short_invoice_details_by_invoice_id(self, invoice_id):
        try:
            query = (
                select(
                    func.json_build_object(
                        "invoice_id", Invoices.invoice_id,                    
                        "invoice_details", func.json_agg(
                            func.json_build_object(
                                "invoice_detail_id", InvoiceDetails.invoice_detail_id,
                                "quantity", InvoiceDetails.quantity,
                                "unit_price", InvoiceDetails.unit_price,
                                "description", InvoiceDetails.description,
                                "cost_center", InvoiceDetails.cost_center,
                                "producto_servicio_value", CatProductosServiciosSat.descripcion.label("producto_servicio_description"),
                                "unitMeasure", func.json_build_object(
                                "description", CatClaveunidadSat.description.label("unidad_description")
                                )
                            )
                        ).label("invoice_details") 
                    )
                )
                .select_from(Invoices)
                .join(InvoiceDetails, Invoices.invoice_id == InvoiceDetails.invoice_id)
                .outerjoin(CatProductosServiciosSat, InvoiceDetails.cat_producto_servicio_id == CatProductosServiciosSat.cat_producto_servicio_id)
                .outerjoin(CatClaveunidadSat, InvoiceDetails.cat_claveunidad_sat_id == CatClaveunidadSat.cat_claveunidad_sat_id)
                .join(InvoiceFixData, InvoiceFixData.invoice_id == Invoices.invoice_id)
                .where(Invoices.invoice_id == invoice_id)  # Filtramos por ID de la factura
                .group_by(Invoices.invoice_id, InvoiceFixData.invoice_fixed_data_id)
            )

            result = self.session.session.exec(query).first()
            return result

        except Exception as e:
            logger.error(f"Error fetching invoice details: {str(e)}")
            return {"error": f"Unexpected error: {str(e)}"}

    def update_invoice(
        self,
        updatedInvoice: Invoices,
        updatedDetails: List[InvoiceDetails],
        updatedClassification: InvoiceClassification,
    ):
        queryInvoices = select(Invoices).where(
            Invoices.invoice_id == updatedInvoice.invoice_id
        )
        currInvoice = self.session_manager.session.exec(queryInvoices).one()
        currInvoice.cost_center = updatedInvoice.cost_center
        currInvoice.updated_at = pendulum.now(tz=TZ)

        for detail_data in updatedDetails:
            queryDetails = select(InvoiceDetails).where(
                InvoiceDetails.invoice_detail_id == detail_data.invoice_detail_id
            )
            currDetail = self.session_manager.session.exec(queryDetails).one()
            currDetail.cost_center = detail_data.cost_center
            currDetail.updated_at = pendulum.now(tz=TZ)
            self.session_manager.session.merge(currDetail)

        queryClassification = select(InvoiceClassification).where(
            InvoiceClassification.invoice_id == updatedInvoice.invoice_id
        )
        currClassification = self.session_manager.session.exec(
            queryClassification
        ).one()
        currClassification.cat_payment_invoice_id = (
            updatedClassification.cat_payment_invoice_id
        )
        currClassification.cat_invoice_type_id = (
            updatedClassification.cat_invoice_type_id
        )
        currClassification.cat_invoice_subcategory_id = (
            updatedClassification.cat_invoice_subcategory_id
        )
        currClassification.cat_invoice_operation_class_id = (
            updatedClassification.cat_invoice_operation_class_id
        )
        currClassification.updated_at = pendulum.now(tz=TZ)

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
            )
            .select_from(invoice_classification)
            .where(invoice_classification.c.invoice_id == invoice_id)
        )
        results = self.session.session.execute(stmt).fetchall()
        return results

    def get_invoices_by_filters(self, filters: FilterBilling):
        """
        Obtiene facturas filtradas con paginación.
        """
        # Construir consulta base
        query = self._build_base_invoice_query()
        
        # Aplicar filtros
        query = self._apply_invoice_filters(query, filters)
        
        # Manejar filtros especiales
        query = self._handle_special_filters(query, filters)
        
        # Ejecutar paginación
        return self._execute_paginated_query(query, filters)
   
    def get_invoices_for_credit_notes(self, filter: FilterBillingCreditNotes):
        CatTaxesIva = aliased(CatTaxes, name="cat_taxes_iva")
        CatTaxesIeps = aliased(CatTaxes, name="cat_taxes_ieps")
        CatTaxesWithheldIva = aliased(CatTaxes, name="cat_taxes_withheld_iva")
        
        query = (
            select(
                Invoices.invoice_id.label("invoice_id"),
                InvoiceFixData.formatted_folio.label("folio"),
                Invoices.customer_id,
                Invoices.object_status_id,
                Invoices.company_id,
                Invoices.subsidiary_id,
                # Invoices.product_id,
                Invoices.date_invoice,
                Invoices.date_create,
                # Invoices.date_upgrade,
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
                # Invoices.business_area,
                # Invoices.observations,
                Invoices.exchange_rate,
                Invoices.payment_condition,
                Invoices.cost_center,
                Invoices.is_electronic,
                # Invoices.requesting_user,
                Invoices.discount,
                Invoices.cat_invoice_outer_id_id,
                Invoices.type_retained,
                Invoices.amount_retained,
                Contract.short_name.label("contrato"),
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
            .join(Customers, Invoices.customer_id == Customers.customer_id, isouter=True)
            .join(CatMonedaSat, Invoices.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id, isouter=True)
            .join(ObjectStatus, Invoices.object_status_id == ObjectStatus.object_status_id, isouter=True)
            .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id, isouter=True)
            .join(InvoiceDetails, Invoices.invoice_id == InvoiceDetails.invoice_id, isouter=True)
            .join(InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id, isouter=True)
            .join(ElectronicPostmark, 
                Invoices.invoice_id == ElectronicPostmark.cfdi_id, 
                isouter=True
            )
            .outerjoin(ContractsInvoice, Invoices.invoice_id == ContractsInvoice.invoice_id)
            .outerjoin(Contract, ContractsInvoice.contract_id == Contract.contract_id)
            .where(
                ElectronicPostmark.operation_type == "ALTA",
                ElectronicPostmark.uuid_postmark != None,
                ElectronicPostmark.object_status_id == Generico.ACTIVO.value
            )
            .outerjoin(CatTaxesIva, Invoices.iva_cat_taxes_id == CatTaxesIva.cat_tax_id)
            .outerjoin(CatTaxesIeps, InvoiceDetails.ieps_cat_taxes_id == CatTaxesIeps.cat_tax_id)
            .outerjoin(CatTaxesWithheldIva, InvoiceDetails.withheld_iva_cat_taxes_id == CatTaxesWithheldIva.cat_tax_id)
            .where(
                ((Invoices.object_status_id == Facturas.PENDIENTE_DE_PAGO.value) |
                (Invoices.object_status_id == Facturas.PAGADA_PARCIALMENTE.value))
            )
            .distinct() 
        )
        
        if filter.date_init:
            date_init = datetime.strptime(filter.date_init, "%d/%m/%Y")
            query = query.where(Invoices.date_invoice >= date_init)
        if filter.date_end:
            date_end = datetime.strptime(filter.date_end, "%d/%m/%Y") 
            query = query.where(Invoices.date_invoice <= date_end)
        if filter.company_id is not None:
            query = query.where(Invoices.company_id == filter.company_id)
        if filter.customer_id is not None:
            query = query.where(Invoices.customer_id == filter.customer_id)
        if filter.customer_integration_id:
            query = query.where(InvoiceFixData.customer_integration_id == filter.customer_integration_id)
        if filter.subsidiary_id is not None:
            query = query.where(Invoices.subsidiary_id == filter.subsidiary_id)
        
        per_page = int(filter.page_size) if filter.page_size > 0 else 40
        page = int(filter.page) if filter.page > 0 else 1
                         
        pagination = PaginationTest(
            session=self.session.session,
            query=query,
            page=page,
            per_page=per_page,
        )
        
        invoices_list = []
        for invoice in pagination.items:
            invoice_data = invoice._asdict()
            invoices_list.append(invoice_data)
        
        updated_invoices = []
        if len(invoices_list) > 0:
            for item in invoices_list:
                balance, total = InvoiceBalanceRepository(
                    self.session.session
                ).calc_invoice_balance(item.get("invoice_id"))

                if balance is not None and balance > 0:
                    item["balance"] = to_decimal_with_two_places(balance)
                    updated_invoices.append(item)

        result = {
            "total_records": pagination.total_records,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total_pages": pagination.total_pages,
            "next_page": pagination.next_page,
            "prev_page": pagination.prev_page,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
            "data": updated_invoices if updated_invoices else [],
        }
        return result

    def get_object_status_ids(self):
        query = select(ObjectStatus.object_status_id, CatStatus.name).join(
            CatStatus,
            ObjectStatus.cat_status_id == CatStatus.cat_status_id,
            isouter=True,
        ) 

        return self.session.session.exec(query).mappings().all()

    def get_relationship_cfdi_filter(self, filter: FilterInvoiceForCFDIRelationship):
        invoices_statuses_list = [Facturas.CANCELADO.value, Facturas.PENDIENTE_DE_PAGO.value]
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
                Contract.short_name.label("contract_short_name"),
                Customers.customer_id,
                Customers.name.label("customer_name"),
                CatStatus.name.label("cat_status_name"),
                ObjectStatus.object_status_id,
                CatMonedaSat.short_name.label("cat_moneda_name"),
                ElectronicPostmark.tracking_folio,
                ElectronicPostmark.uuid_postmark,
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
            .where(Invoices.company_id == filter.company_id)
            .where(Invoices.subsidiary_id == filter.subsidiary_id)
            .where(ObjectStatus.object_status_id.in_(invoices_statuses_list))
            .where(InvoiceFixData.formatted_folio != None)
            .where(ElectronicPostmark.object_status_id == Generico.ACTIVO.value)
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
                ElectronicPostmark.uuid_postmark,
                ObjectStatus.object_status_id,
            )
        )


        if filter.date_invoice_init and filter.date_invoice_end:
            query = query.where(
                Invoices.date_invoice.between(
                    filter.date_invoice_init, filter.date_invoice_end
                )
            )
        elif filter.date_invoice_init:
            query = query.where(Invoices.date_invoice >= filter.date_invoice_init)
        elif filter.date_invoice_end:
            query = query.where(Invoices.date_invoice <= filter.date_invoice_end)

        if filter.contract_id:
            query = query.where(Contract.contract_id == filter.contract_id)
        if filter.customer_id:
            query = query.where(Invoices.customer_id == filter.customer_id)

        pagination = PaginationTest(
            session=self.session.session,
            query=query,
            page=filter.offset,
            per_page=filter.limit,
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

    def invoice_update_by_postmark(self, cfdi_id, folio, user, operation_type, date_cancel):
        table = Invoices
        query_builder = QueryBuilder(table)
        query_builder.add_join(CfdisRelationship, Invoices.invoice_id == CfdisRelationship.related_document_id, is_outer=True)
        query_builder.add_select_columns(Invoices.invoice_id, CfdisRelationship.document_id, CfdisRelationship.related_document_id, CfdisRelationship.cat_tiporelacion_sat_id)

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
                # validar si invoice_id tiene relacion en cfdi_relationship y si el catmotivo es 04 es cancelado por sustitucion
                is_cancelled_by_substitution = str(invoice_result["cat_tiporelacion_sat_id"]) == CatTipoRelacionSat.REPLACE_CFDI_04.value
                invoice_instance.folio = folio
                invoice_instance.updated_at = pendulum.now(tz=TZ)
                invoice_instance.updated_by = user
                if is_cancelled_by_substitution:
                    invoice_instance.object_status_id = Facturas.CANCELADA_POR_SUSTITUCION.value
                elif operation_type == "BAJA" and not is_cancelled_by_substitution:
                    invoice_instance.object_status_id = Facturas.CANCELADO.value
                else:
                    invoice_instance.object_status_id = Facturas.PENDIENTE_DE_PAGO.value
                
                if operation_type == "BAJA":
                    invoice_instance.date_cancel = pendulum.parse(date_cancel)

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

    def set_uncollectible(self, invoice_ids):
        for invoice_id in invoice_ids:
            query = select(Invoices).where(Invoices.invoice_id == invoice_id)
            current_invoice = self.session_manager.session.exec(query).one()

            if(Facturas.COBRABLE.value == str(current_invoice.receivable_class_id)):
                current_invoice.receivable_class_id = Facturas.INCOBRABLE.value
            else:
                current_invoice.receivable_class_id = Facturas.COBRABLE.value
        self.session_manager.session.commit()
        return "Uncollectible done"
    
    def get_customer_invoice_status(self, customer_ids):
        valid_status = [
            Facturas.PAGADA_PARCIALMENTE.value,
            Facturas.PENDIENTE_DE_PAGO.value,
        ]
        
        status_map = {str(customer_id): False for customer_id in customer_ids}
        
        query = (
            select(Invoices.customer_id)
            .where(Invoices.customer_id.in_(customer_ids))
            .where(Invoices.object_status_id.in_(valid_status))
        )
        results = self.session_manager.session.exec(query).all()
        
        for customer_id in results:
            status_map[str(customer_id)] = True
        
        return status_map
    
                
    def get_invoices_for_classification(self, filters: FilterBilling):

        invoices_status = [
            Facturas.PENDIENTE_DE_PAGO.value,
            Facturas.PAGADA_PARCIALMENTE.value
            ]

        cus_obj_est = aliased(ObjectStatus)
        inv_obj_est = aliased(ObjectStatus)
        CustomerState = aliased(CatStatus)
        InvoiceState = aliased(CatStatus)

        credit_notes_cte = (
            select(
                CreditNoteInvoice.invoice_id,
                func.coalesce(func.sum(CreditNoteInvoice.subtotal_related), 0).label("credit_note_related")
            )
            .group_by(CreditNoteInvoice.invoice_id)
            .cte("credit_notes_cte")
        )

        payments_cte = (
            select(
                PaymentInvoice.invoice_id,
                func.round(
                    func.sum(
                        case(
                            (cat_conversion_type.operation == '*', 
                                (PaymentInvoice.amount_related + PaymentInvoice.financial_expense) * PaymentInvoice.exchange_rate),
                            (cat_conversion_type.operation == '/',
                                (PaymentInvoice.amount_related + PaymentInvoice.financial_expense) / PaymentInvoice.exchange_rate),
                            else_=(PaymentInvoice.amount_related + PaymentInvoice.financial_expense)
                        )
                    ), 2
                ).label("adjusted_payment")
            )
            .join(cat_conversion_type, cat_conversion_type.cat_conversion_type_id == PaymentInvoice.cat_conversion_type_id, isouter=True)
            .group_by(PaymentInvoice.invoice_id)
            .cte("payments_cte")
        )

        query = (
            select(
                Subsidiaries.name.label("subsidiary"),
                Customers.short_name.label("clv_customer"),
                Customers.name.label("customer"),
                CustomerState.name.label("customer_status"),
                Invoices.serial_number.label("serie"),
                Invoices.invoice_id.label("document_id"),
                Invoices.folio,
                CatMonedaSat.name.label("currency"),
                Invoices.total.label("amount"),
                Invoices.days_antiquity,
                Invoices.date_invoice.label("document_date"),
                Invoices.date_maturity,
                Invoices.object_status_id.label("doc_status_id"),
                InvoiceState.name.label("doc_status"),
                CustomerNames.customer_name,
                ReceivableClasses.receivable_class_id,
                ReceivableClasses.name.label("receivable_class"),
                func.round(
                    Invoices.subtotal - (func.coalesce(payments_cte.c.adjusted_payment, 0) + func.coalesce(credit_notes_cte.c.credit_note_related, 0)), 2
                ).label("balance")
            )
            .select_from(SharedCustomers)
            .join(
                Customers, Customers.customer_id == SharedCustomers.customer_id
            )
            .join(
                Subsidiaries, 
                Subsidiaries.subsidiary_id == SharedCustomers.subsidiary_id
            )
            .join(
                cus_obj_est,
                cus_obj_est.object_status_id == SharedCustomers.object_status_id
            )
            .join(CustomerState, cus_obj_est.cat_status_id == CustomerState.cat_status_id)
            .join(Invoices, and_(
                SharedCustomers.customer_id == Invoices.customer_id,
                SharedCustomers.subsidiary_id == Invoices.subsidiary_id
            ))
            .join(
                CatMonedaSat, 
                Invoices.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id
            )
            .join(
                inv_obj_est,
                inv_obj_est.object_status_id == Invoices.object_status_id
            )
            .join(
                InvoiceState,
                inv_obj_est.cat_status_id == InvoiceState.cat_status_id
            )
            .join(
                ReceivableClasses,
                Invoices.receivable_class_id == ReceivableClasses.receivable_class_id
            )
            .join(
                InvoiceFixData,
                Invoices.invoice_id == InvoiceFixData.invoice_id, isouter=True
            )
            .join(
                CustomerNames,
                CustomerNames.customer_name_id == InvoiceFixData.customer_name_id,
                isouter=True
            )
            .outerjoin(payments_cte, payments_cte.c.invoice_id == Invoices.invoice_id)
            .outerjoin(credit_notes_cte, credit_notes_cte.c.invoice_id == Invoices.invoice_id)
            .distinct() 
        )

        if filters.object_status_ids:
            query = query.where(Invoices.object_status_id.in_(filters.object_status_ids))
        else:
            query = query.where(Invoices.object_status_id.in_(invoices_status))
        if filters.cat_invoices_types_ids:
            query = query.where(cus_obj_est.object_status_id.in_([StatusClient.ACTIVO.value, StatusClient.CARTERA_VENCIDA.value]))
            query = query.where(Invoices.receivable_class_id.in_(filters.cat_invoices_types_ids))
        else:
            if filters.amount_end:
                initial = filters.amount_init if filters.amount_init else 0
                query = query.where(
                    func.round(
                        Invoices.subtotal - (
                            func.coalesce(payments_cte.c.adjusted_payment, 0) + 
                            func.coalesce(credit_notes_cte.c.credit_note_related, 0)
                        ), 2
                    ).between(initial, filters.amount_end)
                )
            else:
                query = query.where(
                    func.round(
                        Invoices.subtotal - (
                            func.coalesce(payments_cte.c.adjusted_payment, 0) + 
                            func.coalesce(credit_notes_cte.c.credit_note_related, 0)
                        ), 2
                    ) > 0
                )
        if filters.subsidiary_id:
            query = query.where(SharedCustomers.subsidiary_id == filters.subsidiary_id)
        if filters.customer_ids:
            customer_ids = filters.customer_ids

            id_list = customer_ids.split(',')

            query = query.where(SharedCustomers.customer_id.in_(id_list))
        if filters.date_init:
            date_init = datetime.strptime(filters.date_init, "%d/%m/%Y").date()            
            if filters.date_end:
                date_end = datetime.strptime(filters.date_end, "%d/%m/%Y").date()
                query = query.where(func.date(Invoices.date_invoice).between(date_init, date_end))
            else:
                query = query.where(func.date(Invoices.date_invoice) >= date_init)
        if filters.folio_invoice_init:
            query = query.filter(
                cast(Invoices.folio, String).like(f'%{filters.folio_invoice_init}%')
            )
        if filters.status:
            if int(filters.status):
                query = query.where(SharedCustomers.object_status_id == StatusClient.CARTERA_VENCIDA.value)

        subquery = query.subquery()

        count_query = (
            select( subquery.c.doc_status.label("status"), 
                func.count().label("count")
            )
        )

        if filters.cat_invoices_types_ids:
            if len(filters.cat_invoices_types_ids) == 1:
                count_query = (
                    select( 
                        subquery.c.doc_status.label("status"), 
                        func.count().label("count")
                    )
                    .where(subquery.c.doc_status_id.in_(invoices_status))
                    .group_by(subquery.c.doc_status)
                )
            else:
                count_query = (
                    select( 
                        subquery.c.receivable_class.label("status"), 
                        func.count().label("count")
                    )
                    .where(
                        subquery.c.receivable_class_id.in_(filters.cat_invoices_types_ids)
                    )
                    .group_by(subquery.c.receivable_class)
                )
        elif filters.object_status_ids:
            count_query = (
                select(
                    subquery.c.doc_status.label("status"), func.count().label("count")
                )
                .where(subquery.c.doc_status_id.in_(filters.object_status_ids))
                .group_by(subquery.c.doc_status)
            )
        
        results = self.session_manager.session.exec(count_query).all()
        
        if filters.name and filters.name != "0":
            if len(filters.cat_invoices_types_ids) == 1:
                query = query.where(Invoices.object_status_id == invoices_status[int(filters.name)-1])
            else:
                query = query.where(Invoices.receivable_class_id == filters.cat_invoices_types_ids[int(filters.name)-1])

        pagination = PaginationTest(
            session=self.session.session,
            query=query,
            page=int(filters.page),
            per_page=int(filters.max_rows),
        )

        invoices = []
        for item in pagination.items:
            invoice_dict = item._asdict()
            invoices.append(invoice_dict)

        # updated_invoices = []
        # if len(invoices) > 0:
        #     for item in invoices:
        #         balance, total = InvoiceBalanceRepository(
        #             self.session.session
        #         ).calc_invoice_balance(item.get("document_id"))

        #         if balance is not None and balance > 0:
        #             item["balance"] = balance
        #             updated_invoices.append(item)

        return {
            "total_records": pagination.total_records,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total_pages": pagination.total_pages,
            "next_page": pagination.next_page,
            "prev_page": pagination.prev_page,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
            "data": invoices,
            "count": results,
            "all_records": pagination.total_records,
        }
    
    def update_invoice_field(self, updateData: GeneralDocument, field: str = "object_status_id"): 
        now = pendulum.now("America/Mexico_City")

        query = (
            update(Invoices)
            .where(Invoices.invoice_id.in_(updateData.document_ids))
            .values({field: updateData.object_status_id, "updated_at": now})
        )

        result = self.session_manager.session.execute(query)
        self.session_manager.session.commit()

        return result.rowcount if result.rowcount > 0 else 0
    
    def get_data_by_invoice_id(self, model, id):
        return self.session.session.query(model).filter(model.invoice_id == id).all()

    def update_balance_column(self, invoice_id: str, balance: Decimal):
        query = update(Invoices).where(Invoices.invoice_id == invoice_id).values(
            balance=balance
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

    def update_external_invoice(self, invoice_id, invoice_data):
        try:    
            query = update(Invoices).where(Invoices.invoice_id == invoice_id).values(**invoice_data)

            result = self.session_manager.session.execute(query)
            self.session_manager.session.flush()
            
            return result
        
        except Exception as e:
            logger.error(f"\nError updating invoice from external payments event: {str(e)}\n")
            return {"error": str(e)}

    def get_invoice_sync_data(self, invoice_id) -> dict | None:
        invoice = self._fetch_invoice_with_relations(invoice_id)
        
        if invoice is None:
            return None

        data = self._build_invoice_sync_data(invoice)
        return data
    
    def _fetch_invoice_with_relations(self, invoice_id):
        """Fetch invoice with all required relationships loaded."""
        return self.session_manager.session.exec(
            select(Invoices)
            .where(Invoices.invoice_id == invoice_id)
            .options(
                selectinload(Invoices.link_invoices_detail),
                selectinload(Invoices.link_invoices_fix_data)
                    .selectinload(InvoiceFixData.customer_address)
                    .selectinload(CustomerAddress.link_region),
                selectinload(Invoices.link_invoices_fix_data)
                    .selectinload(InvoiceFixData.customer_address)
                    .selectinload(CustomerAddress.link_country),
                selectinload(Invoices.link_invoices_fix_data)
                    .selectinload(InvoiceFixData.customer_names),
                selectinload(Invoices.customer).selectinload(Customers.link_customer_name),
                selectinload(Invoices.company),
                selectinload(Invoices.status).selectinload(ObjectStatus.cat_status),
                selectinload(Invoices.cat_moneda_sat),
                selectinload(Invoices.subsidiary),
                selectinload(Invoices.cat_tax),
            )
        ).first()
    
    def _build_invoice_sync_data(self, invoice) -> dict:
        """Build complete invoice sync data from invoice entity."""
        data = invoice.model_dump()
        
        # Add invoice details
        data["invoice_details"] = [d.model_dump() for d in invoice.link_invoices_detail or []]
        
        # Add related data
        data.update(self._extract_invoice_related_data(invoice))
        data.update(self._extract_customer_address_data(invoice))
        
        return data
    
    def _extract_invoice_related_data(self, invoice) -> dict:
        """Extract related invoice data like company, status, etc."""
        return {
            "invoice_fixed_data": invoice.link_invoices_fix_data.model_dump() if invoice.link_invoices_fix_data else {},
            "customer": invoice.customer.model_dump() if invoice.customer else {},
            "customer_name": invoice.link_invoices_fix_data.customer_names.model_dump() if invoice.link_invoices_fix_data and invoice.link_invoices_fix_data.customer_names else {},
            "company": invoice.company.model_dump() if invoice.company else {},
            "status": invoice.status.model_dump() if invoice.status else {},
            "cat_status": invoice.status.cat_status.model_dump() if invoice.status and invoice.status.cat_status else {},
            "moneda": invoice.cat_moneda_sat.model_dump() if invoice.cat_moneda_sat else {},
            "subsidiary": {
                "subsidiary_id": str(invoice.subsidiary_id),
                "name": invoice.subsidiary.name,
                "short_name": invoice.subsidiary.short_name,
                "long_name": invoice.subsidiary.long_name,
            } if invoice.subsidiary else {},
            "iva_cat_taxes": invoice.cat_tax.model_dump() if invoice.cat_tax else {}
        }
    
    def _extract_customer_address_data(self, invoice) -> dict:
        """Extract customer address and related geographical data."""
        if invoice.link_invoices_fix_data and invoice.link_invoices_fix_data.customer_address:
            addr = invoice.link_invoices_fix_data.customer_address
            return {
                "customer_address": addr.model_dump(),
                "region": addr.link_region.model_dump() if addr.link_region else {},
                "country": addr.link_country.model_dump() if addr.link_country else {}
            }
        else:
            return {
                "customer_address": {},
                "region": {},
                "country": {}
            }
    
    def get_invoices_for_sync_by_customer_id(self, customer_ids: list) -> list:
        three_months_ago = pendulum.now(tz=TZ).subtract(months=3)
        invoices = self._fetch_invoices_by_customer_ids(customer_ids, three_months_ago)
        
        results = []
        for invoice in invoices:
            data = self._build_invoice_sync_data(invoice)
            results.append(data)

        return results
    
    def _fetch_invoices_by_customer_ids(self, customer_ids: list, date_from):
        """Fetch invoices for given customers from a specific date."""
        return self.session_manager.session.exec(
            select(Invoices)
            .where(
                Invoices.customer_id.in_(customer_ids),
                Invoices.date_invoice >= date_from,
                Invoices.object_status_id.in_([
                    Facturas.PAGADA.value,
                    Facturas.PENDIENTE_DE_PAGO.value
                ])
            )
            .options(
                selectinload(Invoices.link_invoices_detail),
                selectinload(Invoices.link_invoices_fix_data)
                    .selectinload(InvoiceFixData.customer_address)
                    .selectinload(CustomerAddress.link_region),
                selectinload(Invoices.link_invoices_fix_data)
                    .selectinload(InvoiceFixData.customer_address)
                    .selectinload(CustomerAddress.link_country),
                selectinload(Invoices.link_invoices_fix_data)
                    .selectinload(InvoiceFixData.customer_names),
                selectinload(Invoices.customer).selectinload(Customers.link_customer_name),
                selectinload(Invoices.company),
                selectinload(Invoices.status).selectinload(ObjectStatus.cat_status),
                selectinload(Invoices.cat_moneda_sat),
                selectinload(Invoices.subsidiary),
                selectinload(Invoices.cat_tax),
            )
        ).all()

    def _build_base_invoice_query(self):
        """Construye la consulta base con todos los joins y selecciones."""
        RelatedFixData = aliased(InvoiceFixData)
        
        return (
            select(*self._get_select_columns(RelatedFixData))
            .join(InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id)
            .join(Company, Invoices.company_id == Company.company_id)
            .join(CatTaxes, Invoices.iva_cat_taxes_id == CatTaxes.cat_tax_id)
            .join(CatMonedaSat, Invoices.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id)
            .join(CatMetodoPagoSat, Invoices.cat_metodopago_sat_id == CatMetodoPagoSat.cat_metodopago_sat_id)
            .join(CatFormaPagoSat, Invoices.cat_formapago_sat_id == CatFormaPagoSat.cat_formapago_sat_id, isouter=True)
            .join(ObjectStatus, Invoices.object_status_id == ObjectStatus.object_status_id)
            .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
            .join(Customers, InvoiceFixData.customer_id == Customers.customer_id)
            .join(ContractsInvoice, ContractsInvoice.invoice_id == Invoices.invoice_id, isouter=True)
            .join(Contract, Contract.contract_id == ContractsInvoice.contract_id, isouter=True)
            .join(ElectronicPostmark, Invoices.invoice_id == ElectronicPostmark.cfdi_id, isouter=True)
            .join(CatRegimenfiscalSat, InvoiceFixData.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id)
            .join(InvoiceClassification, InvoiceClassification.invoice_id == Invoices.invoice_id)
            .join(CatInvoicingTypes, CatInvoicingTypes.cat_invoice_type_id == InvoiceClassification.cat_invoice_type_id, isouter=True)
            .join(CatInvoiceSubTypes, CatInvoiceSubTypes.cat_invoice_subcategory_id == InvoiceClassification.cat_invoice_subcategory_id, isouter=True)
            .join(CatInvoiceOperationClass, CatInvoiceOperationClass.cat_invoice_operation_class_id == InvoiceClassification.cat_invoice_operation_class_id, isouter=True)
            .join(CatPaymentInvoice, CatPaymentInvoice.cat_payment_invoice_id == InvoiceClassification.cat_payment_invoice_id, isouter=True)
            .join(CfdisRelationship, CfdisRelationship.document_id == Invoices.invoice_id, isouter=True)
            .join(RelatedFixData, CfdisRelationship.related_document_id == RelatedFixData.invoice_id, isouter=True)
            .join(CreditNoteInvoice, CreditNoteInvoice.invoice_id == Invoices.invoice_id, isouter=True)
            .join(CreditNoteFixedData, CreditNoteFixedData.credit_note_id == CreditNoteInvoice.credit_note_id, isouter=True)
            .join(PaymentInvoice, PaymentInvoice.invoice_id == Invoices.invoice_id, isouter=True)
            .group_by(*self._get_group_by_columns())
            .where(ElectronicPostmark.object_status_id == Generico.ACTIVO.value)
        )

    def _get_select_columns(self, RelatedFixData):
        """Define todas las columnas del SELECT."""
        return [
            # Columnas básicas de Invoice
            Invoices.invoice_id,
            Invoices.date_invoice,
            Invoices.iva_amount,
            Invoices.iva_amount_withheld,
            Invoices.ieps_amount,
            Invoices.discount,
            Invoices.exchange_rate,
            Invoices.payment_condition,
            Invoices.observations,
            Invoices.folio,
            Invoices.is_electronic,
            Invoices.total,
            Invoices.subtotal,
            Invoices.cost_center,
            Invoices.date_cancel,
            Invoices.amount_retained,
            Invoices.receivable_class_id,
            
            # Columnas relacionadas
            Customers.name.label("customer"),
            func.string_agg(Contract.short_name, ", ").label("contracts"),
            InvoiceFixData.short_name,
            InvoiceFixData.name.label("customer_name"),
            InvoiceFixData.customer_id,
            InvoiceFixData.rfc,
            InvoiceFixData.cp,
            InvoiceFixData.domicilio,
            InvoiceFixData.formatted_folio,
            ObjectStatus.object_status_id,
            CatStatus.name.label("status"),
            CatMonedaSat.name.label("currency"),
            CatMonedaSat.short_name.label("cat_moneda_sat"),
            Invoices.company_id,
            Company.issuing_company_id,
            Company.name.label("company"),
            Company.zip_code,
            CatMetodoPagoSat.short_name.label("metodo_pago"),
            CatMetodoPagoSat.metodopago_sat,
            CatFormaPagoSat.name.label("forma_pago"),
            CatFormaPagoSat.formapago_sat,
            CatRegimenfiscalSat.name.label("regimen_fiscal"),
            CatRegimenfiscalSat.regimenfiscal_sat,
            ElectronicPostmark.document_name,
            func.upper(func.cast(ElectronicPostmark.uuid_postmark, String)).label("uuid_postmark"),
            ElectronicPostmark.tracking_folio,
            ElectronicPostmark.error,
            ElectronicPostmark.postmark_date,
            
            # Columnas calculadas
            *self._get_calculated_columns(RelatedFixData)
        ]


    def _get_calculated_columns(self, RelatedFixData):
        """Define las columnas calculadas complejas."""
        return [
            func.concat(
                CatPaymentInvoice.long_name,
                literal('/'), 
                CatInvoicingTypes.long_name,
                literal('/'), 
                CatInvoiceSubTypes.long_name,
                literal('/'), 
                CatInvoiceOperationClass.long_name
            ).label('inv_classification'),
            
            func.concat(
                func.string_agg(RelatedFixData.formatted_folio, "/"),
                literal('/'), 
                func.string_agg(CreditNoteFixedData.formatted_folio, "/")
            ).label("cfdis_related"),
            
            case(
                (and_(
                    ElectronicPostmark.uuid_postmark.is_(None),
                    Invoices.object_status_id.notin_([Facturas.CANCELADO.value, Facturas.ENV_CANCELACION.value])
                ), True),
                else_=False,
            ).label('view_xml'),
            
            func.count(CreditNoteInvoice.credit_note_invoice_id).label("credit_note_count"),
            func.count(PaymentInvoice.invoice_id).label("payment_count"),
            
            case((
                and_(InvoiceFixData.formatted_folio != None),
                True,
            ), else_=False).label("is_stamped"),
            
            case((
                and_(
                    ElectronicPostmark.operation_type == "ALTA",
                    ElectronicPostmark.error != None,
                    ElectronicPostmark.uuid_postmark == None
                ), True),
                else_=False,
            ).label('stamped_error'),
        ]


    def _get_group_by_columns(self):
        """Define las columnas del GROUP BY."""
        return [
            Invoices.invoice_id,
            InvoiceFixData.invoice_fixed_data_id,
            InvoiceFixData.name,
            Customers.customer_id,
            CatStatus.name,
            CatMonedaSat.name,
            CatMonedaSat.short_name,
            Company.company_id,
            CatMetodoPagoSat.cat_metodopago_sat_id,
            CatFormaPagoSat.cat_formapago_sat_id,
            ElectronicPostmark.electronic_postmark_id,
            CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
            ObjectStatus.object_status_id,
            InvoiceClassification.invoice_id,
            CatInvoicingTypes.long_name,
            CatInvoiceSubTypes.long_name,
            CatInvoiceOperationClass.long_name,
            CatPaymentInvoice.long_name,
        ]


    def _apply_invoice_filters(self, query, filters):
        """Aplica los filtros básicos a la consulta."""
        filter_conditions = [
            (filters.company_ids, lambda q: q.where(Invoices.company_id.in_(filters.company_ids))),
            (filters.object_status_ids, lambda q: q.where(Invoices.object_status_id.in_(filters.object_status_ids))),
            (filters.customers_ids, lambda q: q.where(Invoices.customer_id.in_(filters.customers_ids))),
            (filters.customer_integration_ids, lambda q: q.where(InvoiceFixData.customer_integration_id.in_(filters.customer_integration_ids))),
            (filters.coin_ids, lambda q: q.where(Invoices.cat_moneda_sat_id.in_(filters.coin_ids))),
            (filters.cat_invoices_types_ids, lambda q: q.where(InvoiceClassification.cat_invoice_type_id.in_(filters.cat_invoices_types_ids))),
            (filters.contract_invoice_short, lambda q: q.where(func.upper(Contract.short_name).like(f"%{filters.contract_invoice_short.upper()}%"))),
            (filters.uuid_postmark, lambda q: q.where(ElectronicPostmark.uuid_postmark == filters.uuid_postmark)),
        ]
        
        for condition, filter_func in filter_conditions:
            if condition:
                query = filter_func(query)
        
        return query


    def _handle_special_filters(self, query, filters):
        """Maneja filtros especiales que requieren lógica adicional."""
        # Filtros de fechas
        query = self._apply_date_filters(query, filters)
        
        # Filtros de rangos
        query = self._apply_range_filters(query, filters)
        
        # Filtro de tipo de proceso
        if filters.process_type:
            query = self._apply_process_type_filter(query, filters)
        
        return query


    def _apply_date_filters(self, query, filters):
        """Aplica filtros de fecha."""
        date_init = self._parse_date(filters.date_init) if filters.date_init else None
        date_end = self._parse_date(filters.date_end) if filters.date_end else None

        if date_init or date_end:
            if date_end:
                query = query.where(func.date(Invoices.date_invoice).between(date_init, date_end))
            else:
                query = query.where(func.date(Invoices.date_invoice) >= date_init)
        
        return query


        return results
    
    
    def get_invoice_types(self, invoice_id: str):
        query = (
            select(CatInvoicingTypes.name)
            .join(InvoiceClassification, InvoiceClassification.cat_invoice_type_id == CatInvoicingTypes.cat_invoice_type_id)
            .where(InvoiceClassification.invoice_id == invoice_id)
        )
        result = self.session.exec(query)
        return result.all()
        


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

    def update_date_sent_cancel(self, data):
        query = select(InvoiceFixData).where(
            InvoiceFixData.invoice_id
            == data.get("general_cancellation_data").get("document_uuid")
        )
        fixed_data = self.session_manager.session.exec(query).one()
        fixed_data.date_sent_cancel = pendulum.now(tz=TZ)
        self.session_manager.session.add(fixed_data)

class InvoiceBalanceRepository:

    def __init__(self, session) -> None:
        self.session_manager = session

    def calc_invoice_balance(self, invoice_id):
        balance = 0
        subtotal_payment = 0
        subtotal_relationship = 0
        try:

            credit_note_related = select(
                func.coalesce(func.sum(CreditNoteInvoice.subtotal_related), 0).label("credit_note_related")
            ).join(
                CreditNote, CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id
            ).where(
                (CreditNoteInvoice.invoice_id == invoice_id) &
                (CreditNote.object_status_id != NotasDeCredito.CANCELADO.value) 
            )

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

    def get_data_invoice(self, invoice_id, created_at):
        balance = 0
        subtotal_payment = 0
        subtotal_relationship = 0
        credit_note_related = select(
            func.coalesce(func.sum(CreditNoteInvoice.total_related), 0).label(
                "credit_note_related"
            ),
        ).where(CreditNoteInvoice.invoice_id == invoice_id)

        credit_note_related = self.session_manager.exec(
            credit_note_related
        ).one_or_none()

        payment_invoice_related = select(PaymentInvoice).where(
            PaymentInvoice.invoice_id == invoice_id,
            PaymentInvoice.created_at <= created_at,
        )

        payment_invoice_related = self.session_manager.exec(
            payment_invoice_related
        ).all()

        total_invoice = select(func.coalesce(Invoices.total, 0)).where(
            Invoices.invoice_id == invoice_id
        )

        iva_invoice = (
            select(CatTaxes.tax_number)
            .select_from(Invoices)
            .join(CatTaxes, CatTaxes.cat_tax_id == Invoices.iva_cat_taxes_id)
            .where(Invoices.invoice_id == invoice_id)
        )

        iva_invoice = self.session_manager.exec(iva_invoice).one_or_none()

        invoice_data = (
            select(
                Invoices,
                Customers.name.label("customer_name"),
                Customers.short_name.label("customer_short_name"),
                InvoiceFixData.formatted_folio.label("formatted_folio"),
                Invoices.date_invoice.label("date_invoice"),
                Invoices.subtotal.label("subtotal"),
                Invoices.total
            )
            .join(Customers, Customers.customer_id == Invoices.customer_id)
            .join(Company, Company.company_id == Invoices.company_id)
            .join(InvoiceFixData, InvoiceFixData.invoice_id == Invoices.invoice_id)
            .where(Invoices.invoice_id == invoice_id)
        )

        invoice_data = self.session_manager.exec(invoice_data).one_or_none()

        total_invoice = self.session_manager.exec(total_invoice).one_or_none()
        total_payment = 0

        if payment_invoice_related:

            for payment_invoice in payment_invoice_related:
                logger.info(f"Processing payment invoice: {payment_invoice}")
                payment_amount_total = payment_invoice.amount_total or payment_invoice.amount_related or 0
                exchange_rate = payment_invoice.exchange_rate or 1
                financial_expense = payment_invoice.financial_expense or 0

                subtotal_relationship = round(
                    (
                        payment_amount_total
                        + financial_expense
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
                                / Decimal(exchange_rate),
                                2,
                            )
                        case "/":
                            subtotal_relationship = round(
                                subtotal_relationship
                                * Decimal(exchange_rate),
                                2,
                            )
                        case _:
                            subtotal_relationship = subtotal_relationship

                total_payment += subtotal_relationship

        balance = round(
            Decimal(total_invoice)
            - (Decimal(total_payment) + Decimal(credit_note_related)),
            2,
        )


        subtotal_balance = Decimal(balance) / (1 + Decimal(iva_invoice))
        iva_balance = balance - subtotal_balance

        data_format = {
            "balance": round(subtotal_balance, 2),
            "subtotal_invoice": total_invoice,
            "iva_balance": round(iva_balance, 2),
            "total_balance": balance,
            "iva_invoice": iva_invoice,
            "customer_name": invoice_data.customer_name,
            "formatted_folio": invoice_data.formatted_folio,
            "date_invoice": invoice_data.date_invoice,
            "subtotal": invoice_data.subtotal,
            "customer_short_name": invoice_data.customer_short_name,
        }

        return data_format

    def get_paid_invoice(self, invoice_id):

        credit_note_related = select(
                func.coalesce(func.sum(CreditNoteInvoice.subtotal_related), 0).label("credit_note_related_amount")
            ).join(
                CreditNote, CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id
            ).where(
                (CreditNoteInvoice.invoice_id == invoice_id) &
                (CreditNote.object_status_id != NotasDeCredito.CANCELADO.value) 
            )

        credit_note_related = self.session_manager.exec(credit_note_related).all()

        credit_note_related = credit_note_related if credit_note_related else [0]

        paid_invoice = (
            select(
                func.coalesce(func.sum(PaymentInvoice.amount_related), 0).label("payment_related_amount")
            )
            .where(PaymentInvoice.invoice_id == invoice_id)
        )        
        
        paid_amount_invoice = self.session_manager.exec(paid_invoice).all()

        paid_amount_invoice = paid_amount_invoice if paid_amount_invoice else [0]
        
        paid_amount = round(Decimal(paid_amount_invoice[0]), 2) +  round(Decimal(credit_note_related[0]), 2)

        return paid_amount

    def get_invoice_by_folio_customer(self, filters):
        
        if isinstance(self.session_manager, SessionManager):
            session_manager = self.session_manager.session
        else:
            session_manager = self.session_manager

        query =  (select(Invoices.invoice_id, 
                         InvoiceFixData.formatted_folio,
                         Invoices.total, 
                         Invoices.date_invoice, 
                         func.coalesce(Contract.short_name, 'S/C').label("contract_name"),
                         func.coalesce(Invoices.balance, 0).label("balance"),
                         Company.name.label("company_name"),
                         Invoices.company_id,
                         Company.society,
                         Invoices.customer_id,
                         Invoices.subsidiary_id,
                         Invoices.iva_cat_taxes_id,
                         Invoices.cat_moneda_sat_id,
                         CatMonedaSat.c_moneda,
                         Company.society,
                         InvoiceFixData.rfc,
                         Invoices.customer_id
                         )
            .join(InvoiceFixData, InvoiceFixData.invoice_id == Invoices.invoice_id)
            .join(Company, Company.company_id == Invoices.company_id)
            .join(ContractsInvoice, ContractsInvoice.invoice_id == Invoices.invoice_id, isouter=True)
            .join(Contract, Contract.contract_id == ContractsInvoice.contract_id, isouter=True)
            .join(CatMonedaSat, Invoices.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id)
            .where(and_(InvoiceFixData.formatted_folio == filters.get("folio"), 
                        Invoices.customer_id == filters.get("customer_id"), 
                        Invoices.subsidiary_id == filters.get("subsidiary_id")
                        ))
            )
                
        data_invoice = session_manager.exec(query).all()

        return data_invoice
        



class FilteredInvoiceRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def get_invoices_by_company_client_year(self, filter: FilterInvoicesByCompanyClientYear):
        stmt = select(Invoices, InvoiceFixData).join(
            InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id
        ).where(InvoiceFixData.formatted_folio.is_not(None))

        if filter.subsidiary_id:
            stmt = stmt.where(Invoices.subsidiary_id == filter.subsidiary_id)
        if filter.company_id:
            stmt = stmt.where(Invoices.company_id == filter.company_id)
        if filter.customer_id:
            stmt = stmt.where(Invoices.customer_id == filter.customer_id)
        if filter.invoice_id:
            stmt = stmt.where(Invoices.invoice_id == filter.invoice_id)
        if filter.year:
            stmt = stmt.where(extract("year", Invoices.date_invoice) == filter.year)

        if filter.customer_integration_id:
            stmt = stmt.where(InvoiceFixData.customer_integration_id == filter.customer_integration_id)

        results = self.session_manager.session.exec(stmt).all()

        formatted_results = []
        for invoice, invoice_fix_data in results:
            formatted_result = {
                "invoice_id": invoice.invoice_id,
                "customer_id": invoice.customer_id,
                "company_id": invoice.company_id,
                "subsidiary_id": invoice.subsidiary_id,
                "date_invoice": invoice.date_invoice,
                "cost_center": invoice.cost_center,
                "folio": invoice_fix_data.formatted_folio
            }
            if filter.customer_integration_id:
                formatted_result["customer_integration_id"] = invoice_fix_data.customer_integration_id

            formatted_results.append(formatted_result)

        return formatted_results
