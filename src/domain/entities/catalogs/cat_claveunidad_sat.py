from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid


class CatClaveunidadSat(ModelBase, table=True):
    __tablename__ = "cat_claveunidad_sat"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_claveunidad_sat_id"
    cat_claveunidad_sat_id: uuid.UUID = Field(primary_key=True, default=None)
    claveunidad_sat: str = Field(default=None)
    description: str = Field(default=None)
    object_status_id: Optional[uuid.UUID]
