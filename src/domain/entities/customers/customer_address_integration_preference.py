import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List
from domain.entities.customers.customer_names_integration import CustomerNamesIntegration
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.customers.customer_names import CustomerNames

class CustomerAddressIntegrationPreference(ModelBase, table=True):
    __tablename__ = "customer_address_integration_preference"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_address_integration_preference_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_name_integration_id: uuid.UUID = Field(
        default=None,)
    customer_address_integration_id: uuid.UUID = Field(
        default=None)
    subsidiary_id: uuid.UUID = Field(
        default=None)
