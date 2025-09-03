from datetime import date
from decimal import Decimal
from sqlmodel import Field
from typing import Optional
from uuid import UUID
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class OrderDetail(ModelBase, table=True):
    __tablename__ = "order_details"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    
    order_detail_id: UUID = Field(primary_key=True)
    order_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.orders.order_id")
    concept: Optional[str] = None
    contract_integration_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.contracts.contract_id")
    cat_moneda_sat_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_moneda_sat.cat_moneda_sat_id")
    cat_tax_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_taxes.cat_tax_id")
    product_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.products.product_id")
    total_amount: Optional[Decimal] = None
    begin_date: Optional[date] = None
    end_date: Optional[date] = None
    lock_sale: Optional[bool] = None
    cat_other_incomes_type_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_other_incomes_types.cat_other_incomes_type_id")
    cat_profitability_destination_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_profitability_destinations.cat_profitability_destination_id")
    is_timbre_prensa: Optional[bool] = None
    special_event_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.special_events.special_event_id")
    credit_note_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.credit_notes.credit_note_id")
    credit_note_folio: Optional[str] = None
    external_id: Optional[str] = Field(default=None, max_length=25)
    object_status_id: UUID = Field(foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")