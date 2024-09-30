import uuid
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class PaymentReceipt(ModelBase, table=True):
    __tablename__ = "integration_payment_receipt"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    integration_payment_receipt_id: uuid.UUID = Field(primary_key=True, default=None)
    payment_id: uuid.UUID = Field(default=None)
    invoice_id: uuid.UUID = Field(default=None)
    rel_id: uuid.UUID = Field(default=None)
    is_available: str = Field(default=None)

