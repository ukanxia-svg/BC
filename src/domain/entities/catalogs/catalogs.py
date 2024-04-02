from typing import Optional
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
import uuid
from domain.utils.constants import SCHEMA_BILLING

class Catalogs(ModelBase, table=True):
    __tablename__ = "catalogs"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "catalog_id"
    catalog_id: uuid.UUID = Field(default=None, primary_key=True)
    name: str = Field(max_length=252)
    long_name: Optional[str] = Field(default=None, max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    catalog_type: Optional[str] = Field(default="")
    object_status_id: Optional[uuid.UUID]
