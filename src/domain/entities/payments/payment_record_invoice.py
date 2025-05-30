from decimal import Decimal
import uuid
import datetime
from typing import Optional
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class PaymentRecordInvoice(ModelBase, table=True):
    __tablename__ = "payment_record_invoice"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "payment_record_invoice_id"
    payment_record_invoice_id: uuid.UUID = Field(primary_key=True, default=None)
    payment_record_id: uuid.UUID = Field(default=None)
    invoice_id: uuid.UUID = Field(default=None)
    customer_id: uuid.UUID = Field(default=None)
    company_id: uuid.UUID = Field(default=None)
    subsidiary_id: uuid.UUID = Field(default=None)
    payment_date: datetime.datetime = Field(default=None)
    payment_invoice_relation_date: datetime.datetime = Field(default=None)
    amount_related: Decimal = Field(default=0)
    cat_conversion_type_id: uuid.UUID = Field(default=None)
    exchange_rate: Decimal = Field(default=0)
    tax_id: uuid.UUID = Field(default=None)
    reference_bankfeed: str = Field(default=None)
    cat_moneda_sat_id: uuid.UUID = Field(default=None)
    financial_expense: Decimal = Field(default=0)
    amount_total: Decimal = Field(default=0)
    amount_tax: Decimal = Field(default=0)
    amount_retention: Decimal = Field(default=0)
