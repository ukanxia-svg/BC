from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid


class CatMotivocancelacionSat(ModelBase, table=True):
    __tablename__ = "cat_motivocancelacion_sat"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_motivocancelacion_sat_id: uuid.UUID = Field(primary_key=True, default=None)
    motivocancelacion_sat: str = Field(default=None)
    description: str = Field(default=None)
    object_status_id: Optional[uuid.UUID]
