from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid


class ContractInvoice(ModelBase, table=True):
    __tablename__ = "contracts_invoice"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    contract_invoice_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    invoice_id: Optional[uuid.UUID] = Field(
        foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id", default=None
    )
    contract_id: Optional[uuid.UUID] = Field(
        foreign_key=f"{SCHEMA_BILLING}.contracts.contract_id", default=None
    )
    percentage: Optional[int] = Field(default=None)
    total_amount: Optional[float] = Field(default=None)
    subtotal_amount: Optional[float] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id", default=None
    )
