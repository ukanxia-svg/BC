from datetime import date, datetime
from typing import TYPE_CHECKING, List, Optional

from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

if TYPE_CHECKING:
    from domain.entities.invoice.invoices_batch import InvoicesBatch

class InvoicesBatchDetail(ModelBase, table=True):
    __tablename__ = "invoices_batch"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_batch_detail_id: uuid.UUID = Field(primary_key=True, default=None)
    invoice_batch_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.invoices_batch.invoice_batch_id"
    )
    cantidad: str = Field(default=None)
    precio_unitario: str = Field(default=None)
    descuento: str = Field(default=None)
    producto: str = Field(default=None)
    medida: str = Field(default=None)
    concepto: str = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)
    created_at: str = Field(default=None)
    updated_at: str = Field(default=None)
    invoices: "InvoicesBatch" = Relationship(back_populates="link_invoices_batch")