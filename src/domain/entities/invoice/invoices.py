from datetime import datetime
from typing import TYPE_CHECKING, List

from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase, ModelSerialize
from utils.ModelsResponses.cat_forma_pago import CatFormaPagoOutput
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from sqlmodel import Field, Relationship, SQLModel
import uuid

if TYPE_CHECKING:
    from domain.entities.invoice.invoice_details import InvoiceDetails
    from domain.entities.invoice.invoice_fix_data import InvoiceFixData
    from domain.entities.invoice.invoice_classification import InvoiceClassification
    from domain.entities.invoice.flight_plan import FlightPlan
    from domain.entities.invoice.invoice_cuenta_terceros import (InvoiceCuentaTerceros)
    from domain.entities.customers.customers import Customers
    from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
class InvoiceDetailsOutput(SQLModel):
    invoice_detail_id: uuid.UUID
    quantity: float|None
    unit_price: float|None
    subtotal: float|None
    total: float|None

class CustomerOutput(SQLModel):
    name: str
    rfc: str

class InvoiceFixedDataOutput(SQLModel):
    invoice_fixed_data_id: uuid.UUID
    short_name : str
    name : str
    rfc : str
    cp : str

class InvoicesOutput(ModelSerialize):
    invoice_id: uuid.UUID
    folio: float|None
    customer_id: uuid.UUID
    company_id: uuid.UUID
    date_invoice: datetime
    iva_amount: str|None
    ieps_amount: str|None
    cost_center: str|None
    exchange_rate: str|None
    payment_condition: str|None
    cost_center: str|None
    iva_amount_withheld: str|None
    observations: str|None
    link_invoices_detail: list[InvoiceDetailsOutput] = []
    link_invoices_fix_data: list[InvoiceFixedDataOutput] = []
    customer: CustomerOutput = {}
    forma_pago: CatFormaPagoOutput|None = {}
    cat_moneda_sat: CatMonedaSat|None = {}

class Invoices(ModelBase, table=True):
    __tablename__ = "invoices"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_id: uuid.UUID = Field(primary_key=True, default=None)
    folio: str = Field(default=None)
    customer_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customers.customer_id")
    object_status_id: uuid.UUID = Field(default=None)
    company_id: uuid.UUID = Field(default=None)
    subsidiary_id: uuid.UUID = Field(default=None)
    product_id: uuid.UUID = Field(default=None)
    date_invoice: str = Field(default=None)
    date_create: str = Field(default=None)
    date_upgrade: str = Field(default=None)
    subtotal: str = Field(default=None)
    total: str = Field(default=None)
    iva_amount: str = Field(default=None)
    ieps_amount: str = Field(default=None)
    iva_amount_withheld: str = Field(default=None)
    iva_cat_taxes_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_taxes.cat_tax_id")
    ieps_cat_taxes_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_taxes.cat_tax_id")
    withheld_iva_cat_taxes_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_taxes.cat_tax_id")
    cat_metodopago_sat_id: uuid.UUID = Field(default=None,foreign_key=f"{SCHEMA_BILLING}.cat_metodopago_sat.cat_metodopago_sat_id",)
    cat_formapago_sat_id: uuid.UUID = Field(default=None,foreign_key=f"{SCHEMA_BILLING}.cat_formapago_sat.cat_formapago_sat_id",)
    cat_moneda_sat_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_moneda_sat.cat_moneda_sat_id")
    business_area: str = Field(default=None)
    observations: str = Field(default=None)
    exchange_rate: str = Field(default=None)
    payment_condition: str = Field(default=None)
    cost_center: str = Field(default=None)
    is_electronic: str = Field(default=None)
    requesting_user: str = Field(default=None)
    discount: str = Field(default=None)
    cat_invoice_outer_id_id: uuid.UUID = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)

    link_invoices_detail: list["InvoiceDetails"] = Relationship(back_populates="invoice_data_detail")
    link_invoices_fix_data: list["InvoiceFixData"] = Relationship(back_populates="invoice_fix_data")
    customer: "Customers" = Relationship(back_populates="link_customers")
    forma_pago: "CatFormaPagoSat" = Relationship(back_populates="link_forma_de_pagos")
    cat_moneda_sat: "CatMonedaSat" = Relationship(back_populates="link_moneda_sat")
    link_invoices_clasification: List["InvoiceClassification"] = Relationship(back_populates="invoice_classification")
    link_invoices_flight_plan: List["FlightPlan"] = Relationship(back_populates="invoice_data_flight_plan")
    link_invoice: List["InvoiceCuentaTerceros"] = Relationship(back_populates="invoice_cuenta")
