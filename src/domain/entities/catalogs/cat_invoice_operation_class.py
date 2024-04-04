from typing import TYPE_CHECKING, List, Optional
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoice_classification import InvoiceClassification

class CatInvoiceOperationClass(ModelBase, table=True):
    __tablename__ = "cat_invoice_operation_class"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_invoice_operation_class_id"
    cat_invoice_operation_class_id: uuid.UUID = Field(default=None, primary_key=True)
    name: str = Field(max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    long_name: Optional[str] = Field(default=None, max_length=252)
    object_status_id: Optional[uuid.UUID]
    cat_invoice_subcategory_id: Optional[uuid.UUID]

    link_invoice_operation_class : List["InvoiceClassification"] = Relationship(back_populates="invoice_operation_class")
