import uuid
import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from domain.utils.constants import SCHEMA_BILLING

class BankfeedPayment(SQLModel, table=True):
    __tablename__ = "bankfeed_payment"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "bankfeed_payment_id"
    bankfeed_payment_id: uuid.UUID = Field(primary_key=True, default=None)
    bank_institution: Optional[str] = Field(default=None)
    company_bankfeed: Optional[str] = Field(default=None)
    concept: Optional[str] = Field(default=None)
    bank_account: Optional[str] = Field(default=None)
    bank_link: Optional[str] = Field(default=None)
    payment_date: Optional[datetime.datetime] = Field(default=None)
    serial_number: Optional[int] = Field(default=None)
    payment_method: Optional[str] = Field(default=None)
    total_amount: Optional[float] = Field(default=None)
    currency: Optional[str] = Field(default=None)
    reference: Optional[str] = Field(default=None)
    ip: Optional[str] = Field(default=None)
    exchange_type: Optional[float] = Field(default=None)
    customers_reference_key: Optional[str] = Field(default=None)
    operation_number: Optional[int] = Field(default=None)
    bankfeed_detail: Optional[str] = Field(default=None)
    banco_emisor: Optional[str] = Field(default=None)
    rfc_banco_emisor: Optional[str] = Field(default=None)
    banco_receptor: Optional[str] = Field(default=None)
    rfc_banco_receptor: Optional[str] = Field(default=None)
    banco_ordenante: Optional[str] = Field(default=None)
    rfc_banco_ordenante: Optional[str] = Field(default=None)
    user_create: Optional[str] = Field(default=None)
    create_date: Optional[datetime.datetime] = Field(default=None)


class Payment(SQLModel, table=True):
    __tablename__ = "payment"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    __primary_key__ = "payment_id"
    payment_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    total_amount: Optional[float] = Field(default=None)
    subtotal_amount: Optional[float] = Field(default=None)
    cat_tax_id: Optional[uuid.UUID] = Field(default=None)
    tax_amount: Optional[int] = Field(default=None)
    financial_expense: Optional[int] = Field(default=None)
    serial_number: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    bank_account: Optional[str] = Field(default=None)
    bank_link: Optional[str] = Field(default=None)
    cat_formapago_sat_id: Optional[uuid.UUID] = Field(default=None)
    cat_banking_institution_id: Optional[uuid.UUID] = Field(default=None)
    cat_moneda_sat_id: Optional[uuid.UUID] = Field(default=None)
    customers_reference_key: Optional[str] = Field(default=None)
    reference_bankfeed: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime.datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime.datetime] = Field(default=None)
