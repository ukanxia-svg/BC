import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from domain.entities.customers.customers import Customers
    from domain.entities.companies.subsidiary import Subsidiaries


class SharedCustomers(ModelBase, table=True):
    __tablename__ = "shared_customers"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    shared_customer_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customers.customer_id")
    subsidiary_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id")
    references_key: str = Field(default=None, max_length=50)
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")

    link_subsidiary: "Subsidiaries" = Relationship(
        back_populates="link_shared_customers"
    )
    link_customers: "Customers" = Relationship(
        back_populates="link_shared_customers"
    )