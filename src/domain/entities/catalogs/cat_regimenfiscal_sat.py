from typing import TYPE_CHECKING, List, Optional
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoice_fix_data import InvoiceFixData
    from src.domain.entities.invoice.invoice_cuenta_terceros import InvoiceCuentaTerceros

class CatRegimenfiscalSat(ModelBase, table=True):
    __tablename__ = "cat_regimenfiscal_sat"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_regimenfiscal_sat_id"
    cat_regimenfiscal_sat_id: uuid.UUID = Field(primary_key=True, default=None)
    regimenfiscal_sat: str = Field(default=None)
    short_name: str = Field(default=None)
    name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: Optional[uuid.UUID]
    
    link_invoice_regimen_fiscal : List["InvoiceFixData"] = Relationship(back_populates = "invoice_regimen_fiscal")
    link_invoice_cuenta_regimen_fiscal : List["InvoiceCuentaTerceros"] = Relationship(back_populates = "invoice_cuenta_regimen_fiscal")