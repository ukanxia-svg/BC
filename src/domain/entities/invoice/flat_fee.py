import uuid
import datetime
from typing import Optional
from ..base_entity import ModelBase

from sqlmodel import Field
from domain.utils.constants import SCHEMA_BILLING

class CatPeriodTypes(ModelBase, table=True):
    __tablename__ = "cat_period_types"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_period_type_id"
    cat_period_type_id: uuid.UUID = Field(primary_key=True, default=None)
    name: Optional[str] = Field(primary_key=True, default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )

class FlatFees(ModelBase, table=True):
    __tablename__ = "flat_fees"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "flat_fee_id"
    flat_fee_id: uuid.UUID = Field(primary_key=True, default=None)
    contract_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.contracts.contract_id"    
    ),
    cat_period_type_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_period_types.cat_period_type_id"
    ),
    flat_fee_amount: Optional[int] = Field(default=0)
    date_payment: Optional[datetime.datetime] = Field(default=None)
    flat_fee_number: Optional[int] = Field(default=0)
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"    
    )
    

class FlatFeeInvoices(ModelBase, table=True):
    __tablename__ = "flat_fee_invoices"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "flat_fee_id"
    flat_fee_invoice_id: uuid.UUID = Field(primary_key=True, default=None)
    flat_fee_id: uuid.UUID = Field(primary_key=True, default=None)
    invoice_id: uuid.UUID = Field(primary_key=True, default=None)
    subtotal_amount: Optional[int] = Field(default=0)
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"    
    )