import datetime
from typing import TYPE_CHECKING, Optional, List
from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid


class InvoicePromissoryNote(ModelBase, table=True):
    __tablename__ = "invoice_promissory_note"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_promissory_note_id: Optional[uuid.UUID] = Field(
        default=None,
        primary_key=True,
    )
    invoice_id: Optional[uuid.UUID] = Field(default=None)
    promissory_note_id: Optional[uuid.UUID] = Field(default=None)
    contract_id: Optional[uuid.UUID] = Field(default=None)
    related_amount: Optional[float] = Field(default=None)
    cat_tax_id: Optional[uuid.UUID] = Field(default=None)
    related_tax_amount: Optional[float] = Field(default=None)
    invoice_promissory_note_date: Optional[datetime.datetime] = Field(default=None)
    invoice_promissory_note_user: Optional[str] = Field(default=None)
    exchange_rate_amount: Optional[float] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
