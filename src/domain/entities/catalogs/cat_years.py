from typing import Optional
from sqlmodel import Field, SQLModel

from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid



class CatYears(ModelBase, table=True):
    __tablename__ = "cat_weeks"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "year"
    year: Optional[str] = Field(default=None, primary_key=True)
    object_status_id: Optional[uuid.UUID] = Field(default=None)