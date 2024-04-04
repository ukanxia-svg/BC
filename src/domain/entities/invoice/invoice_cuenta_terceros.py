from typing import TYPE_CHECKING, Optional, List
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoices import Invoices
    from src.domain.entities.invoice.invoice_details import InvoiceDetails
    from src.domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat

class InvoiceCuentaTerceros(ModelBase, table=True):
    __tablename__ = "invoice_cuenta_terceros"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_cuenta_terceros_id: uuid.UUID = Field(primary_key=True, default=None)
    invoice_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id")
    invoice_detail_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.invoice_details.invoice_detail_id")
    cat_regimenfiscal_sat_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_regimenfiscal_sat.cat_regimenfiscal_sat_id")
    rfc: str = Field(default=None)
    name: str = Field(default=None)
    cp: str = Field(default=None)
    address: str = Field(default=None)

    invoice_cuenta_terceros_detail: List["InvoiceDetails"] = Relationship(back_populates="link_invoices_cuenta_terceos_detail")
    invoice_cuenta: List["Invoices"] = Relationship(back_populates="link_invoice")
    invoice_cuenta_regimen_fiscal : List["CatRegimenfiscalSat"] = Relationship(back_populates = "link_invoice_cuenta_regimen_fiscal")
