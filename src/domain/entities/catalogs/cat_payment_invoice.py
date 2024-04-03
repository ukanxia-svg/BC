from typing import TYPE_CHECKING, List, Optional
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoice_classification import InvoiceClassification

class CatPaymentInvoice(ModelBase, table=True):
    __tablename__ = "cat_payment_invoice"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_payment_invoice_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: Optional[uuid.UUID]

    link_invoice_payment_invoice : List["InvoiceClassification"] = Relationship(back_populates="invoice_payment_invoice")
