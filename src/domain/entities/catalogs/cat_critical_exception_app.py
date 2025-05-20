import datetime
from typing import Optional
import uuid
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class CatCriticalExceptionApp(ModelBase, table=True):
    __tablename__ = "cat_critical_exception_app"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_critical_exception_app_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    name: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime.datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime.datetime] = Field(default=None)