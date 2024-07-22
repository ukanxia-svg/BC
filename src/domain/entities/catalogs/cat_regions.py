from typing import Optional
from sqlmodel import Field

from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

class CatRegions(ModelBase, table=True):
    __tablename__ = "cat_regions"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_region_id"
    cat_region_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")