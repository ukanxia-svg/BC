import uuid
import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from domain.utils.constants import SCHEMA_BILLING

class BankDeposit(SQLModel, table=True):
    __tablename__ = "bank_deposit"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "bank_deposit_id"
    bank_deposit_id: uuid.UUID = Field(primary_key=True, default=None)
    bankfeed_payment_id: Optional[uuid.UUID] = Field(default=None)
    cat_institutions_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    concept: Optional[str] = Field(default=None)
    bank_account: Optional[str] = Field(default=None)
    bank_link: Optional[str] = Field(default=None)
    bank_deposit_date: Optional[datetime.datetime] = Field(default=None)
    serial_number: Optional[int] = Field(default=None)
    cat_formapago_sat_id: Optional[int] = Field(default=None)
    total_amount: Optional[float] = Field(default=None)
    cat_moneda_sat_id: Optional[uuid.UUID] = Field(default=None)
    reference_bankfeed: Optional[str] = Field(default=None)
    exchange_type: Optional[int] = Field(default=None)
    customers_reference_key: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime.datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime.datetime] = Field(default=None)
