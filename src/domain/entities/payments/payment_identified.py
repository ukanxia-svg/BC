import uuid
import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class IdentifiedPayments(ModelBase, table=True):
    __tablename__ = "identified_payments"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "identified_payment_id"
    identified_payment_id: uuid.UUID = Field(primary_key=True, default=None)
    week: Optional[str] = Field(default=None)
    payment_date: Optional[datetime.date] = Field(default=None)
    customer_short_name: Optional[str] = Field(default=None)
    customer_name: Optional[str] = Field(default=None)
    exchange_rate: Optional[int] = Field(default=None)
    payment_amount: Optional[str] = Field(default=None)
    payment_amount_mxn: Optional[str] = Field(default=None)
    bussines_area: Optional[str] = Field(default=None)
    banking_institution: Optional[str] = Field(default=None)
    bank_account: Optional[str] = Field(default=None)
    reference: Optional[str] = Field(default=None)
    company_name: Optional[str] = Field(default=None)
    business_area_id: Optional[str] = Field(default=None)
    target_account: Optional[str] = Field(default=None)
    wsi_folio: Optional[str] = Field(default=None)
    payment_method: Optional[str] = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)
    tax_percentage: Optional[str] = Field(default=None)
    payment_id: Optional[uuid.UUID] = Field(default=None)
    cat_formapago_sat_id: Optional[str] = Field(default=None)
    cat_concept_payment_id: Optional[str] = Field(default=None)