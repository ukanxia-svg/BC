from typing import Optional
import uuid
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class Account(ModelBase, table=True):
    __tablename__ = "accounts"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    account_id: uuid.UUID = Field(primary_key=True, default=None)
    service_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_services.service_id")
    name: Optional[str] = Field(default=None)
    configuration_tag: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    created_at: Optional[str] = Field(default=None)
    updated_at: Optional[str] = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)

class CatService(ModelBase, table=True):
    __tablename__ = "cat_services"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    service_id: uuid.UUID = Field(primary_key=True, default=None)
    name: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    created_at: Optional[str] = Field(default=None)
    updated_at: Optional[str] = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
