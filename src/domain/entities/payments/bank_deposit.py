from decimal import Decimal
import uuid
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from domain.utils.constants import SCHEMA_BILLING


class BankDeposit(SQLModel, table=True):
    __tablename__ = "bank_deposit"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "bank_deposit_id"
    bank_deposit_id: uuid.UUID = Field(primary_key=True, default=None)
    bankfeed_payment_id: Optional[uuid.UUID] = Field(default=None)
    cat_banking_institution_id: Optional[uuid.UUID] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    concept: Optional[str] = Field(default=None)
    bank_account: Optional[str] = Field(default=None)
    bank_link: Optional[str] = Field(default=None)
    bank_deposit_date: Optional[datetime] = Field(default=None)
    serial_number: Optional[str] = Field(default=None)
    cat_formapago_sat_id: Optional[uuid.UUID] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=0)
    cat_moneda_sat_id: Optional[uuid.UUID] = Field(default=None)
    reference_bankfeed: Optional[str] = Field(default=None)
    exchange_type: Optional[Decimal] = Field(default=0)
    customers_reference_key: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    operation_number: Optional[str] = Field(default="0")
    banco_emisor: Optional[str] = Field(default=None)
    rfc_emisor: Optional[str] = Field(default=None)
    banco_receptor: Optional[str] = Field(default=None)
    rfc_receptor: Optional[str] = Field(default=None)
    banco_ordenante: Optional[str] = Field(default=None)
    rfc_ordenante: Optional[str] = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime] = Field(default=None)
    customer_integration_id: Optional[uuid.UUID] =Field(default=None)
    date_association: Optional[datetime] = Field(default=None)
    company_id_origin: Optional[uuid.UUID] =Field(default=None)
    subsidiary_id_origin: Optional[uuid.UUID] =Field(default=None)
    bank_deposit_id_origin: Optional[uuid.UUID] =Field(default=None)
    external_id: Optional[str] = Field(default=None)
