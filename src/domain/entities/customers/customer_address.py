import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.customers.customer_names import CustomerNames


class CustomerAddress(ModelBase, table=True):
    __tablename__ = "customers_address"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_address_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_name_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customer_names.customer_name_id"
    )
    locality: str = Field(default=None, max_length=200)
    borough: str = Field(default=None, max_length=200)
    state: str = Field(default=None, max_length=200)
    street: str = Field(default=None, max_length=252)
    outdoor_number: str = Field(default=None, max_length=10)
    indoor_number: str = Field(default=None, max_length=10)
    neighborhood: str = Field(default=None, max_length=252)
    zip_code: str = Field(default=None, max_length=20)
    defualt_for_customer_name: str = Field(default=None)
    country: str = Field(default=None, max_length=30)
    object_status_id: uuid.UUID = Field(default=None)

    customer_name_data_customer_address: List["CustomerNames"] = Relationship(
        back_populates="link_customer_address"
    )
