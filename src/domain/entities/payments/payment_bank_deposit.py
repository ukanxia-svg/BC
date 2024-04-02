import uuid
import datetime
from typing import Optional
from sqlmodel import SQLModel, Field


class PaymentBankDeposit(SQLModel, table=True):
    __tablename__ = "payment_bank_deposit"
    __table_args__ = {"schema": "BILLING-COLLECT", "extend_existing": True}
    __primary_key__ = "payment_bank_deposit_id"
    payment_bank_deposit_id: uuid.UUID = Field(primary_key=True, default=None)
    payment_id: Optional[uuid.UUID] = Field(default=None)
    bank_deposit_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime.datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime.datetime] = Field(default=None)
