import datetime

from typing import TYPE_CHECKING, Optional, List

from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

if TYPE_CHECKING:
    from domain.entities.contracts.contracts_invoice import ContractsInvoice


class Contract(ModelBase, table=True):
    __tablename__ = "contracts"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "contract_id"
    contract_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    contract_integration_id: Optional[uuid.UUID] = Field(default=None)
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None, index=True)
    long_name: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(
        foreign_key=f"{SCHEMA_BILLING}.customers.customer_id", default=None
    )
    company_id: Optional[uuid.UUID] = Field(default=None)
    product_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    cat_payment_method_id: Optional[uuid.UUID] = Field(default=None)
    cat_contract_type_id: Optional[uuid.UUID] = Field(default=None)
    cat_invoice_type_id: Optional[uuid.UUID] = Field(default=None)
    cat_tax_id: Optional[uuid.UUID] = Field(default=None)
    cat_investment_contract_type_id: Optional[uuid.UUID] = Field(default=None)
    cat_invoice_group_id: Optional[uuid.UUID] = Field(default=None)
    cat_moneda_sat_id: Optional[uuid.UUID] = Field(default=None)
    begin_date: Optional[datetime.datetime] = Field(default=None)
    end_date: Optional[datetime.datetime] = Field(default=None)
    year: Optional[str] = Field(default=None)
    amount: Optional[int] = Field(default=None)
    comments: Optional[str] = Field(default=None)
    overbill_authorization: Optional[bool] = Field(default=False)
    overbill_amount: Optional[int] = Field(default=None)
    business_area_id: uuid.UUID = Field(default=None)
    customer_integration_id: uuid.UUID = Field(default=None)
    contract_integration_id: uuid.UUID = Field(default=None)
    contract_invoice: List["ContractsInvoice"] = Relationship(
        back_populates="link_contract"
    )
