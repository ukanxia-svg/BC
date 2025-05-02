from typing import TYPE_CHECKING, List, Optional
import uuid
from sqlmodel import Field, Relationship

from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from domain.entities.invoice.invoices import Invoices
    

class CatTaxes(ModelBase, table=True):
    __tablename__ = "cat_taxes"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_tax_id"
    cat_tax_id: uuid.UUID = Field(default=None, primary_key=True)
    cat_type_tax_id: Optional[uuid.UUID] = Field(default=None)
    name: Optional[str] = Field(default=None, max_length=100)
    tax_number: Optional[float] = Field(default=None)
    tax_percentage: Optional[float] = Field(default=None)
    name: str = Field(max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    long_name: Optional[str] = Field(default=None, max_length=252)
    objeto_impuesto: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID]
    invoice: "Invoices" = Relationship(
        back_populates="iva_cat_taxes_id",
    )