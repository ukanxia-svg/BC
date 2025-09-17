from typing import TYPE_CHECKING, Optional, List
from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

if TYPE_CHECKING:
    from domain.entities.contracts.contracts import Contract
    from domain.entities.invoice.invoices import Invoices

class ContractsInvoice(ModelBase, table=True):
    __tablename__ = "contracts_invoice"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    contract_invoice_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    invoice_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id"
    )
    contract_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.contracts.contract_id"
    )
    percentage: Optional[float] = Field(default=None)
    total_amount: Optional[float] = Field(default=None)
    subtotal_amount: Optional[float] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )
    link_contract: "Contract" = Relationship(
        back_populates="contract_invoice"
    )
    link_invoice: "Invoices" = Relationship(
        back_populates="link_contract_invoice"
    )
    external_id : str = Field(default=None)
