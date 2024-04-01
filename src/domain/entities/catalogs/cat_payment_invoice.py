from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase

import uuid


class CatPaymentInvoice(ModelBase, table=True):
    __tablename__ = "cat_payment_invoice"
    __table_args__ = {"schema": "BILLING-COLLECT", "extend_existing": True}
    cat_payment_invoice_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: Optional[uuid.UUID]
