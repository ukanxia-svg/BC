from typing import TYPE_CHECKING, Optional, List
from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

class Subsidiaries(ModelBase, table=True):
    __tablename__ = "subsidiaries"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    subsidiary_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    subsidiary_type_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_subsidiaries_type.subsidiary_type_id")
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)
    zip_code: str = Field(default=None)
    const_centre: str = Field(default=None)