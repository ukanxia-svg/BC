from typing import Optional
from sqlmodel import Field

from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

class CatNeighborhoods(ModelBase, table=True):
    __tablename__ = "cat_neighborhoods"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_neighborhood_id"
    cat_neighborhood_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    cat_zip_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_zips.cat_zip_id")
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")