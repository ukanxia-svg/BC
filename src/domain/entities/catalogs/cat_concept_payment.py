from decimal import Decimal
from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid


class ConceptPayment(ModelBase, table=True):
    __tablename__ = "cat_concept_payment"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_concept_payment_id: Optional[uuid.UUID] = Field(primary_key=True)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    description: Optional[str] = Field(default=None)
    concept_key: Optional[float] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    with_tax: Optional[Decimal] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
