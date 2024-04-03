from typing import TYPE_CHECKING, List, Optional
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

if TYPE_CHECKING:
    from src.domain.entities.invoice.general_public import GeneralPublic
class CatPeriodicidadSat(ModelBase, table=True):
    __tablename__ = "cat_periodicidad_sat"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_periodicidad_sat_id"
    cat_periodicidad_sat_id: uuid.UUID = Field(default=None, primary_key=True)
    periodicidad_sat: str = Field(max_length=252)
    name: str = Field(max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    long_name: Optional[str] = Field(default=None, max_length=252)
    object_status_id: Optional[uuid.UUID]

    general_public_perioricidad : List["GeneralPublic"] = Relationship(back_populates="link_general_public_perioridiicidad")
