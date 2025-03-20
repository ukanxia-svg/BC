import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field

from domain.utils.constants import SCHEMA_BILLING

from ..base_entity import ModelBase

aux = Field(default_factory=uuid.uuid4, primary_key=True)

class PaymentSupplementGroup(ModelBase, table=True):
    __tablename__ = "payment_supplement_group"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "payment_supplement_group_id"
    payment_supplement_group_id: uuid.UUID = aux
    payment_supplement_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment_supplement.payment_supplement_id"
    )
    group_number: int = Field(default=None, ge=0)
    payment_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payments.payment_id"
    )
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime] = Field(default=None)
