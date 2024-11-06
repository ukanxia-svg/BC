import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from domain.utils.constants import SCHEMA_BILLING
from typing import TYPE_CHECKING, Optional, List

if TYPE_CHECKING:
    from src.domain.entities.customers.customers import Customers

class CustomerNamesIntegrationPreferences(ModelBase, table=True):
    __tablename__ = "customer_names_integration_preference"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_names_integration_preference_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_name_integration_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customer_names_integration.customer_name_integration_id"
    )
    customer_integration_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customers_integration.customer_integration_id"
    )
    subsidiary_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id"
    )
