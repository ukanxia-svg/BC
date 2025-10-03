
from sqlmodel import SQLModel, Field
from typing import Optional
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class OtherIncomeInvoice(ModelBase, table=True):
    __tablename__ = "other_income_invoices"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    
    other_income_invoice_id: UUID = Field(primary_key=True)
    invoice_id: UUID = Field(foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id")
    other_income_detail_id: UUID = Field(foreign_key=f"{SCHEMA_BILLING}.other_incomes_details.other_income_detail_id")
    subtotal: Optional[Decimal] = None
    object_status_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")
    external_id: Optional[str] = Field(default=None, max_length=25)
