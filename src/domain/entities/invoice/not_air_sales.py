import uuid
import datetime
from typing import Optional
from ..base_entity import ModelBase

from sqlmodel import Field, SQLModel
from domain.utils.constants import SCHEMA_BILLING

class NotAirSales(ModelBase, table=True):
    __tablename__ = "not_air_sales"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True }
    __primary_key_name__ = "not_air_sale_id"
    not_air_sale_id: uuid.UUID = Field(primary_key=True, default=None)
    subsidiary_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id"
    )
    folio_number: Optional[int] = Field(default=0)
    name: Optional[str] = Field(default=None)
    date_begin_not_air_sale: Optional[datetime.datetime] = Field(default=None)
    date_end_not_air_sale: Optional[datetime.datetime] = Field(default=None)
    cat_not_air_sale_type_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_not_air_sale_types.cat_not_air_sale_types"
    )
    customer_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.customers.customer_id"
    )
    contract_id: Optional[uuid.UUID] = Field(default=None)
    iva_cat_taxes_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_taxes.cat_tax_id"
    )
    cat_moneda_sat_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_moneda_sat.cat_moneda_sat_id"
    )
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )

class NotAirSaleDetails(ModelBase, table=True):
    __tablename__ = "not_air_sale_details"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True }
    __primary_key_name__ = "not_air_sale_detail_id"
    not_air_sale_detail_id: uuid.UUID = Field(primary_key=True, default=None)
    not_air_sale_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.not_air_sales.not_air_sale_id"
    )
    detail_number: Optional[int] = Field(default=0)
    name: Optional[str] = Field(default=None)
    not_air_sale_amount: Optional[float] = Field(default=None)
    not_air_sale_profit_amount: Optional[float] = Field(default=0)
    date_not_air_sale_detail: Optional[datetime.datetime] = Field(default=None)
    is_billed: Optional[bool] = Field(default=False)
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"    
    )

class NotAirSaleInvoices(SQLModel, table=True):
    __tablename__ = "not_air_sale_invoices"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True }
    __primary_key_name__ = "not_air_sale_invoice_id"
    not_air_sale_invoice_id: uuid.UUID = Field(primary_key=True, default=None)
    not_air_sale_detail_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.not_air_sale_details.not_air_sale_detail_id"
    )
    invoice_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id"
    )
    subtotal_amount: Optional[float] = Field(default=0)
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )

class CatNotAirSaleTypes(SQLModel, table=True):
    __tablename__ = "cat_not_air_sale_types"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True }
    __primary_key_name__ = "cat_not_air_sale_type_id"
    cat_not_air_sale_type_id: uuid.UUID = Field(primary_key=True, default=None)
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    is_account_forsale: Optional[bool] = Field(default=True)
    is_send_sap: Optional[bool] = Field(default=True)
    is_event: Optional[bool] = Field(default=False)
    is_billable: Optional[bool] = Field(default=True)
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )