from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase

import uuid


class CatInvoicingTypes(ModelBase, table=True):
    __tablename__ = "cat_invoice_types"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    __primary_key_name__ = "cat_invoice_type_id"
    cat_invoice_type_id: uuid.UUID = Field(default=None, primary_key=True)
    name: str = Field(max_length=252)
    description: Optional[str] = Field(default=None, max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    object_status_id: Optional[uuid.UUID]
