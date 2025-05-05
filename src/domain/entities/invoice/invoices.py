from datetime import date, datetime
from typing import TYPE_CHECKING, List, Optional

from domain.entities.invoice.receivable_classes import ReceivableClasses
from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

if TYPE_CHECKING:
    from domain.entities.invoice.invoice_details import InvoiceDetails
    from domain.entities.invoice.invoice_fix_data import InvoiceFixData
    from domain.entities.invoice.invoice_classification import InvoiceClassification
    from domain.entities.invoice.flight_plan import FlightPlan
    from domain.entities.invoice.invoice_cuenta_terceros import InvoiceCuentaTerceros
    from domain.entities.customers.customers import Customers
    from domain.entities.companies.company import Company
    from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
    from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
    from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
    from domain.entities.catalogs.object_status import ObjectStatus
    from domain.entities.addendas.addendas import RegistersAddendasHeaders, RegistersAddendasDetails
    from domain.entities.companies.subsidiary import Subsidiaries
    from domain.entities.contracts.contracts_invoice import ContractsInvoice
    from domain.entities.catalogs.cat_taxes import CatTaxes

class Invoices(ModelBase, table=True):
    __tablename__ = "invoices"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_id: uuid.UUID = Field(primary_key=True, default=None)
    folio: str = Field(default=None, index=True)
    customer_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customers.customer_id",  index=True
    )
    object_status_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id",  index=True
    )
    inv_object_status_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id",  index=True
    )
    company_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.companies.company_id",  index=True
    )
    subsidiary_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id",
        index=True
    )
    product_id: uuid.UUID = Field(default=None)
    date_invoice: str = Field(default=None, index=True)
    date_create: str = Field(default=None)
    date_upgrade: str = Field(default=None)
    subtotal: str = Field(default='0')
    total: str = Field(default='0',  index=True)
    iva_amount: str = Field(default='0')
    ieps_amount: str = Field(default='0')
    amount_retained: str = Field(default='0')
    type_retained: str = Field(default=None)
    iva_amount_withheld: str = Field(default='0')
    iva_cat_taxes_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_taxes.cat_tax_id"
    )
    cat_metodopago_sat_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_metodopago_sat.cat_metodopago_sat_id",
    )
    cat_formapago_sat_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_formapago_sat.cat_formapago_sat_id",
    )
    cat_moneda_sat_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_moneda_sat.cat_moneda_sat_id",  index=True
    )
    business_area_id: uuid.UUID = Field(default=None)
    observations: str = Field(default=None)
    exchange_rate: str = Field(default=None)
    payment_condition: str = Field(default=None)
    cost_center: str|None = Field(default=None)
    is_electronic: str = Field(default=False)
    requesting_user: str = Field(default=None)
    days_antiquity : str = Field(default='0')
    discount: str|None = Field(default='0.00')
    cat_invoice_outer_id_id: uuid.UUID = Field(default=None)
    cat_serie_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_series.cat_serie_id"
    )
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)
    date_maturity: Optional[date] = Field(default=None)
    date_block_customer: Optional[date] = Field(default=None)
    date_printed: str = Field(default=None)
    is_printed: bool = Field(default=False)
    cat_motivocancelacion_sat_id: Optional[uuid.UUID] = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_motivocancelacion_sat.cat_motivocancelacion_sat_id"
    )
    cancellation_user: Optional[str] = Field(default=None)
    date_cancel: Optional[date] = Field(default=None)
    cancellation_reason: Optional[str] = Field(default=None)
    cat_reasons_cancellation_id: Optional[uuid.UUID] = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_reasons_cancellation.cat_reasons_cancellation_id"
    )
    reason_cancellation_forced: Optional[str] = Field(default=None)
    receivable_class_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.receivable_classes.receivable_class_id"
    )
    serial_number: str = Field(default=None)
    identificacion_trib: str = Field(default=None)
    amount_transferred: str|None = Field(default=None)
    retained_fee: str|None = Field(default=None)
	
    link_invoices_detail: list["InvoiceDetails"] = Relationship(
        back_populates="invoice_data_detail"
    )
    balance: str = Field(default='0')
    link_invoices_fix_data: "InvoiceFixData" = Relationship(
        back_populates="invoice_fix_data"
    )
    customer: "Customers" = Relationship(back_populates="link_customers")
    status: "ObjectStatus" = Relationship(
        back_populates="link_object_status",
        sa_relationship_kwargs={
            "foreign_keys": "[Invoices.object_status_id]"  # string literal para referencia diferida
        }
    )

    inv_status: "ObjectStatus" = Relationship(
        back_populates="invoices_invoice_status",
        sa_relationship_kwargs={
            "foreign_keys": "[Invoices.inv_object_status_id]"  # referencia diferida también como cadena literal
        }
    )
    forma_pago: "CatFormaPagoSat" = Relationship(back_populates="link_forma_de_pagos")
    metodo_pago: "CatMetodoPagoSat" = Relationship(
        back_populates="link_metodo_de_pagos"
    )
    cat_moneda_sat: "CatMonedaSat" = Relationship(back_populates="link_moneda_sat")
    company: "Company" = Relationship(back_populates="linkCompany")
    subsidiary: "Subsidiaries" = Relationship(back_populates="link_subsidiary")
    link_invoices_clasification: list["InvoiceClassification"] = Relationship(
        back_populates="invoice_classification"
    )
    link_invoices_flight_plan: list["FlightPlan"] = Relationship(
        back_populates="invoice_data_flight_plan"
    )
    link_invoice: List["InvoiceCuentaTerceros"] = Relationship(
        back_populates="invoice_cuenta"
    )
    link_addenda_header_invoice: list["RegistersAddendasHeaders"] = Relationship( back_populates="addenda_header_invoice" )
    link_addenda_header_invoice_details: list["RegistersAddendasDetails"] = Relationship( back_populates="addenda_header_invoice_details" )
    link_contract_invoice: list["ContractsInvoice"] = Relationship(
        back_populates="link_invoice"
    )
    cat_tax: "CatTaxes" = Relationship(
        back_populates="invoices"
    )
