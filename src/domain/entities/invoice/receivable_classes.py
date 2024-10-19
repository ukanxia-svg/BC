import uuid
from typing import Optional
from sqlmodel import Field, Relationship
from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase

class ReceivableClasses(ModelBase, table=True):
    __tablename__ = "receivable_classes"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True }
    __primary_key_name__ = "receivable_class_id"
    receivable_class_id: uuid.UUID = Field(primary_key=True, default=None)
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )