import uuid
import datetime
from typing import Optional
from ..base_entity import ModelBase

from sqlmodel import Field
from domain.utils.constants import SCHEMA_BILLING


class OtherIncomeInvoice(ModelBase, table=True):
    __tablename__ = "other_income_invoices"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "other_income_invoice_id"
    other_income_invoice_id: uuid.UUID = Field(primary_key=True, default=None)
    invoice_id: Optional[uuid.UUID] = Field(default=None)
    other_income_detail_id: Optional[uuid.UUID] = Field(default=None)
    subtotal: Optional[int] = Field(default=0)
    external_id: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    

class OtherIncomesDetails(ModelBase, table=True):
    __tablename__ = "other_incomes_details"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "other_income_detail_id"
    other_income_detail_id: uuid.UUID = Field(primary_key=True, default=None)
    order_detail_id: Optional[uuid.UUID] = Field(default=None)
    other_income_detail_date: Optional[datetime.datetime] = Field(default=None)
    program_id: Optional[uuid.UUID] = Field(default=None)
    cat_program_section_id: Optional[uuid.UUID] = Field(default=None)
    other_income_detail_amount: Optional[int] = Field(default=0)
    channel_id: Optional[uuid.UUID] = Field(default=None)
    channel_group_id: Optional[uuid.UUID] = Field(default=None)
    cat_network_id: Optional[uuid.UUID] = Field(default=None)
    cat_transmitter_id: Optional[uuid.UUID] = Field(default=None)
    cat_country_id: Optional[uuid.UUID] = Field(default=None)
    cat_state_id: Optional[uuid.UUID] = Field(default=None)
    center_cost: Optional[int] = Field(default=0)
    sap_account_id: Optional[uuid.UUID] = Field(default=None)
    is_invoiced: Optional[bool] = Field(default=False)
    status_sap: Optional[str] = Field(default=None)
    accounting_date: Optional[datetime.datetime] = Field(default=None)
    profit_amount: Optional[int] = Field(default=0)
    accounting_document_number: Optional[str] = Field(default=None)
    detail_lock_sale: Optional[bool] = Field(default=False)
    external_id: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)


class CatOtherIncomesType(ModelBase, table=True):
    __tablename__ = "cat_other_incomes_type"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_other_incomes_type_id"
    cat_other_incomes_type_id: uuid.UUID = Field(primary_key=True, default=None)
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    is_account_forsale: Optional[bool] = Field(default=False)
    is_send_sap: Optional[bool] = Field(default=False)
    is_event: Optional[bool] = Field(default=False)
    is_billable: Optional[bool] = Field(default=False)
    external_id: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)


class SubsidiariesOtherIncomesTypes(ModelBase, table=True):
    __tablename__ = "subsidiaries_other_incomes_types"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "subsidiaries_other_incomes_types_id"
    subsidiaries_other_incomes_types_id: uuid.UUID = Field(primary_key=True, default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    cat_other_incomes_type_id: Optional[uuid.UUID] = Field(default=None)
    is_negative: Optional[bool] = Field(default=False)
    external_id: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)


class Orders(ModelBase, table=True):
    __tablename__ = "orders"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "order_id"
    order_id: uuid.UUID = Field(primary_key=True, default=None)
    order_code: Optional[int] = Field(default=0)
    order_description: Optional[str] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    business_area_id: Optional[uuid.UUID] = Field(default=None)
    external_id: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
