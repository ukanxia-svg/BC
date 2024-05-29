from typing import Optional
from sqlmodel import Field, SQLModel
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid


class Contract(ModelBase, table=True):
    __tablename__ = "contracts"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "contract_id"

    contract_id: uuid.UUID = Field(primary_key=True, default_factory=uuid.uuid4)
    name: str
    short_name: str
    long_name: str
    object_status_id: uuid.UUID
    customer_id: uuid.UUID
    company_id: uuid.UUID
    subsidiary_id: uuid.UUID
    product_id: uuid.UUID
    cat_contract_type_id: uuid.UUID
    cat_payment_method_id: uuid.UUID
    cat_tax_id: uuid.UUID
    cat_invoice_type_id: uuid.UUID
    cat_invoice_group_id: uuid.UUID
    cat_investment_contract_type_id: uuid.UUID
    begin_date: str
    end_date: str
    year: int
    amount: float
    comments: Optional[str] = Field(default=None)
    cat_moneda_sat_id: uuid.UUID
