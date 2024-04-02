import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    from src.domain.entities.customers.customer_names import CustomerNames


class CustomerAddress(ModelBase, table=True):
    __tablename__ = "customers_address"
    __table_args__ = {"schema": "BILLING-COLLECT", "extend_existing": True}
    customer_address_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_name_id: uuid.UUID = Field(
        default=None, foreign_key="BILLING-COLLECT.customer_names.customer_name_id"
    )
    street: str = Field(default=None, max_length=252)
    outdoor_number: str = Field(default=None, max_length=10)
    indoor_number: str = Field(default=None, max_length=10)
    neighborhood: str = Field(default=None, max_length=252)
    zip_code: str = Field(default=None, max_length=20)
    defaul: str = Field(default=None)
    country: str = Field(default=None, max_length=30)
    object_status_id: uuid.UUID = Field(default=None)

    customer_name_data_customer_address: List["CustomerNames"] = Relationship(
        back_populates="link_customer_address"
    )
