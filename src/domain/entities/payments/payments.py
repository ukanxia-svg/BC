from decimal import Decimal
import uuid
import datetime
from typing import Optional
from sqlmodel import Index, SQLModel, Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class Payment(ModelBase, table=True):
    __tablename__ = "payment"
    __table_args__ = (
         Index("idx_customer_id", "customer_id"),
         Index("idx_reference_bankfeed", "reference_bankfeed"),
         Index("ids_company_id", "company_id"),
         Index("idx_payment_date", "payment_date"),
        {"schema": SCHEMA_BILLING, "extend_existing": True}
        )
    __primary_key_name__ = "payment_id"
    payment_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    payment_date: Optional[datetime.datetime] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=0)
    subtotal_amount: Optional[Decimal] = Field(default=0)
    cat_tax_id: Optional[uuid.UUID] = Field(default=None)
    tax_amount: Optional[Decimal] = Field(default=0)
    financial_expense: Optional[Decimal] = Field(default=0)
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
    retention: Optional[Decimal] = Field(default=0)
    financial_expense_apply: Optional[bool] = Field(default=False)
    bank_deposit_id: Optional[uuid.UUID] = Field(default=None)
    cat_concept_payment_id: Optional[uuid.UUID] = Field(default=None)
    customer_integration_id: Optional[uuid.UUID] = Field(default=None)
    balance: str = Field(default='0')
    external_id: Optional[str] = Field(default=None)
