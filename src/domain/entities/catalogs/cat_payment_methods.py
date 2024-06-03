from typing import Optional

from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid


class CatPaymentMethod(ModelBase):
    __tablename__ = "cat_payment_methods"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_payment_method_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
