import uuid
import datetime
from typing import Optional
from ..base_entity import ModelBase

from sqlmodel import Field
from domain.utils.constants import SCHEMA_BILLING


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


class OtherIncomesDetails(ModelBase, table=True):
    __tablename__ = "order_details"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "order_detail_id"
    order_detail_id: uuid.UUID = Field(primary_key=True, default=None)
    order_id: Optional[uuid.UUID] = Field(default=None)
    concept: Optional[str] = Field(default=None)
    contract_id: Optional[uuid.UUID] = Field(default=None)
    cat_moneda_sat_id: Optional[uuid.UUID] = Field(default=None)
    cat_tax_id: Optional[uuid.UUID] = Field(default=None)
    product_id: Optional[uuid.UUID] = Field(default=None)
    total_amount: Optional[int] = Field(default=0)
    begin_date: Optional[datetime.datetime] = Field(default=None)
    end_date: Optional[datetime.datetime] = Field(default=None)
    lock_sale: Optional[bool] = Field(default=False)
    cat_other_incomes_type_id: Optional[uuid.UUID] = Field(default=None)
    cat_profitability_destination_id: Optional[uuid.UUID] = Field(default=None)
    is_timbre_prensa: Optional[bool] = Field(default=False)
    special_event_id: Optional[uuid.UUID] = Field(default=None)
    credit_note_id: Optional[uuid.UUID] = Field(default=None)
    credit_note_folio: Optional[str] = Field(default=None)
    external_id: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)