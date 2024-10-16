from typing import TYPE_CHECKING, List, Optional
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

class CatInvoiceSubTypes(ModelBase, table=True):
    __tablename__ = "cat_invoice_subcategories"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_invoice_subcategory_id"
    cat_invoice_subcategory_id: uuid.UUID = Field(default=None, primary_key=True)
    name: str = Field(max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    long_name: Optional[str] = Field(default=None, max_length=252)
    cat_invoice_type_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)

