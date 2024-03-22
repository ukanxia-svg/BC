from typing import TYPE_CHECKING, Optional, List
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoices import Invoices
    from src.domain.entities.invoice.invoice_details import InvoiceDetails

class InvoiceCuentaTerceros(ModelBase, table=True):
    __tablename__ = "invoice_cuenta_terceros"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    invoice_cuenta_terceros_id : uuid.UUID = Field(primary_key=True, default=None)
    invoice_id: uuid.UUID = Field(default=None, foreign_key="billing-collect.invoices.invoice_id")
    invoice_detail_id: uuid.UUID = Field(default=None, foreign_key="billing-collect.invoice_details.invoice_detail_id")
    cat_regimenfiscal_sat_id: uuid.UUID = Field(default=None)
    rfc: str = Field(default=None)
    name: str = Field(default=None)
    cp: str = Field(default=None)
    address: str = Field(default=None)

    # invoice_cuenta_terceros : List["Invoices"] = Relationship(back_populates="link_invoices_cuenta_terceros")
    invoice_cuenta_terceros_detail : List["InvoiceDetails"] = Relationship(back_populates="link_invoices_cuenta_terceos_detail")
