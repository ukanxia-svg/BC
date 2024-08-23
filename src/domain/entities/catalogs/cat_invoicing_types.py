from typing import TYPE_CHECKING, List, Optional
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

if TYPE_CHECKING:
    from domain.entities.invoice.invoice_classification import InvoiceClassification
    from domain.entities.catalogs.subsidiary_invoice_types import SubsidiaryInvoiceTypes

class CatInvoicingTypes(ModelBase, table=True):
    __tablename__ = "cat_invoice_types"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_invoice_type_id"
    cat_invoice_type_id: uuid.UUID = Field(default=None, primary_key=True)
    name: str = Field(max_length=252)
    long_name: Optional[str] = Field(default=None, max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    object_status_id: Optional[uuid.UUID]

    link_invoices_type: list["InvoiceClassification"] = Relationship(
        back_populates="invoice_type"
    )
    subsidiary_invoice_types: List["SubsidiaryInvoiceTypes"] = Relationship(
        back_populates="cat_invoice_type",
        # primaryjoin="SubsidiaryInvoiceTypes.cat_invoice_type_id==CatInvoicingTypes.cat_invoice_type_id"
    )

