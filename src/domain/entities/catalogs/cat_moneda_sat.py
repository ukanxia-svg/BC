from typing import TYPE_CHECKING, Optional, ForwardRef
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

if TYPE_CHECKING:
    from domain.entities.invoice.invoices import Invoices
else:
    Invoices = ForwardRef('Invoices')

class CatMonedaSat(ModelBase, table=True):
    __tablename__ = "cat_moneda_sat"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_moneda_sat_id"
    cat_moneda_sat_id: uuid.UUID = Field(default=None, primary_key=True)
    c_moneda: str = Field(max_length=252)
    name: str = Field(max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    long_name: Optional[str] = Field(default=None, max_length=252)
    object_status_id: Optional[uuid.UUID]

    link_moneda_sat : Optional[ForwardRef("Invoices")] = Relationship(back_populates="cat_moneda_sat")
