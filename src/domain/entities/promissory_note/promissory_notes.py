import datetime
from typing import Optional

from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid


class PromissoryNote(ModelBase, table=True):
    __tablename__ = "promissory_notes"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    promissory_note_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    contract_id: Optional[uuid.UUID] = Field(
        foreign_key=f"{SCHEMA_BILLING}.contracts.contract_id", default=None
    )
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    promissory_note_type_id: Optional[uuid.UUID] = Field(default=None)
    tax_id: Optional[uuid.UUID] = Field(default=None)
    amount: Optional[str] = Field(default=None)
    tax_amount: Optional[str] = Field(default=None)
    consecutive: Optional[int] = Field(default=None)
    reference: Optional[str] = Field(default=None)
    settled: Optional[int] = Field(default=None)
    record_date: Optional[datetime.datetime] = Field(default=None)
    expiration_date: Optional[datetime.datetime] = Field(default=None)
    settled_amount: Optional[int] = Field(default=None)
    applied_amount: Optional[int] = Field(default=None)
