import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List, Optional
from domain.utils.constants import SCHEMA_BILLING

class CatCustomerAddressTypes(ModelBase, table=True):
    __tablename__ = "cat_customer_address_types"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_customer_address_type_id"
    cat_customer_address_type_id: uuid.UUID = Field(primary_key=True, default=None)
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")