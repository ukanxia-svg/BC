import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.customers.customer_names import CustomerNames

class CustomerAddressPreference(ModelBase, table=True):
    __tablename__ = "customer_address_preference"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_address_preference_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_name_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customer_names.customer_name_id"
    )
    customer_address_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customers_address.customer_address_id"
    )
    subsidiary_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id"
    )

    # customer_name_data_customer_address_preference: List["CustomerNames"] = Relationship(
    #     back_populates="link_customer_address_preference"
    # )