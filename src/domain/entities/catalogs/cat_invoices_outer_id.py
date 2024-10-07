from typing import Optional

from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid


class CatInvoicesOuterId(ModelBase, table=True):
    __tablename__ = "cat_invoices_outer_id"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_invoice_outer_id_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    invoice_outer_id_value: Optional[str] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)