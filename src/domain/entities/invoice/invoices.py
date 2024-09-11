from datetime import date, datetime
from typing import TYPE_CHECKING, List, Optional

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
    from domain.entities.addendas.addendas import RegistersAddendasHeaders


class Invoices(ModelBase, table=True):
    __tablename__ = "invoices"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_id: uuid.UUID = Field(primary_key=True, default=None)
    folio: str = Field(default=None)
    customer_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customers.customer_id"
    )
    object_status_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )
    company_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.companies.company_id"
    )
    subsidiary_id: uuid.UUID = Field(default=None)
    product_id: uuid.UUID = Field(default=None)
    date_invoice: str = Field(default=None)
    date_create: str = Field(default=None)
    date_upgrade: str = Field(default=None)
    subtotal: str = Field(default=None)
    total: str = Field(default=None)
    iva_amount: str = Field(default=None)
    ieps_amount: str = Field(default=None)
    amount_retained: str = Field(default=None)
    type_retained: str = Field(default=None)
    iva_amount_withheld: str = Field(default=None)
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
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_moneda_sat.cat_moneda_sat_id"
    )
    business_area_id: uuid.UUID = Field(default=None)
    business_area: str = Field(default=None)
    observations: str = Field(default=None)
    exchange_rate: str = Field(default=None)
    payment_condition: str = Field(default=None)
    cost_center: str = Field(default=None)
    status: str = Field(exclude=True)
    is_electronic: str = Field(default=None)
    requesting_user: str = Field(default=None)
    discount: str = Field(default=None)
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
    cat_motivocancelacion_sat_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_motivocancelacion_sat.cat_motivocancelacion_sat_id"
    )
    cancellation_user: Optional[str] = Field(default=None)
    date_cancel: Optional[date] = Field(default=None)
    cancellation_reason: Optional[str] = Field(default=None)
    serial_number: str = Field(default=None)
