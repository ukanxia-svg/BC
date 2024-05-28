import datetime
from decimal import Decimal
from typing import Optional
import uuid
from sqlalchemy import Column
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class cat_conversion_type(ModelBase, table=True):
    __tablename__ = "cat_conversion_type"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_conversion_type_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    name: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    conversion_from: Optional[int] = Field(default=None)
    conversion_to: Optional[int] = Field(default=None)
    operation: Optional[str] = Field(default=None)
    conversion_reverse_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime.datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime.datetime] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)