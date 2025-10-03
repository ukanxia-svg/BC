
from decimal import Decimal
from sqlmodel import Field
from typing import Optional
from uuid import UUID
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class OtherIncome(ModelBase, table=True):
    __tablename__ = "other_incomes"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    
    other_income_id: UUID = Field(primary_key=True)
    order_id: UUID = Field(foreign_key=f"{SCHEMA_BILLING}.orders.order_id")
    total_amount: Decimal
    cat_other_incomes_type_id: UUID = Field(foreign_key=f"{SCHEMA_BILLING}.cat_other_incomes_types.cat_other_incomes_type_id")
    cat_profitability_destination_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_profitability_destinations.cat_profitability_destination_id")
    is_timbre_prensa: Optional[bool] = None
    special_event_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.special_events.special_event_id")
    credit_note_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.credit_notes.credit_note_id")
    credit_note_folio: Optional[str] = Field(default=None, max_length=30)
    folio_oi: Optional[Decimal] = None
    channel_group_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.channel_groups.channel_group_id")
    is_invoice: Optional[bool] = None