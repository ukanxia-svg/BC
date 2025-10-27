from decimal import Decimal
import uuid
import datetime
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class PaymentRecord(ModelBase, table=True):
    __tablename__ = "payment_records"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "payment_record_id"
    payment_record_id: uuid.UUID = Field(primary_key=True, default=None)
    date_payment_record: datetime.datetime = Field(default=None)
    customer_id: uuid.UUID = Field(default=None)
    customer_short_name: str = Field(default=None)
    name: str = Field(default=None)
    company_id: uuid.UUID = Field(default=None)
    company_name: str = Field(default=None)
    subsidiary_id: uuid.UUID = Field(default=None)
    subsidiary_name: str = Field(default=None)
    cat_moneda_sat_id: uuid.UUID = Field(default=None)
    moneda: str = Field(default=None)
    total_amount: Decimal = Field(default=0)
    subtotal_amount: Decimal = Field(default=0)
    cat_tax_id: uuid.UUID = Field(default=None)
    iva_tax_percentage: Decimal = Field(default=0)
    tax_amount: Decimal = Field(default=0)
    financial_expense: Decimal = Field(default=0)
    retention: Decimal = Field(default=0)
    reference_bankfeed: str = Field(default=None)
    bank_account: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    invoice_status: str = Field(default=None)
    cat_formapago_sat_id: uuid.UUID = Field(default=None)
    formapago_sat: str = Field(default=None)
    proof_payment: bool = Field(default=False)
    proof_payment_archive: str = Field(default=None)
    proof_payment_date: datetime.datetime = Field(default=None)
    proof_retention: bool = Field(default=False)
    proof_retention_archive: str = Field(default=None)
    proof_retention_date: datetime.datetime = Field(default=None)
    proof_extra: bool = Field(default=False)
    proof_extra_archive: str = Field(default=None)
    proof_extra_date: datetime.datetime = Field(default=None)
    user_id: uuid.UUID = Field(default=None)
    reason_rejection: str = Field(default=None)
    process_date: datetime.datetime = Field(default=None)
    