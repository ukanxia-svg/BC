import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.customers.customer_names import CustomerNames
    from domain.entities.invoice.invoices import Invoices


class Customers(ModelBase, table=True):
    __tablename__ = "customers"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_id: uuid.UUID = Field(primary_key=True, default=None)
    short_name: str = Field(default=None)
    name: str = Field(default=None, max_length=252)
    long_name: str = Field(default=None, max_length=252)
    rfc: str = Field(default=None, max_length=50)
    zip_code: str = Field(default=None, max_length=10)
    sap_reference: str = Field(default=None, max_length=255)
    cie_sap: str = Field(default=None, max_length=255)
    subsidiary_id: str = Field(default=None, max_length=255)
    object_status_id: uuid.UUID = Field(default=None)

    link_customer_name: List["CustomerNames"] = Relationship(
        back_populates="customer_data_customer_name"
    )
    link_customers: list["Invoices"] = Relationship(
        back_populates="customer"
    )