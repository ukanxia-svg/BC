from typing import TYPE_CHECKING, List, Optional
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

if TYPE_CHECKING:
    from src.domain.entities.invoice.general_public import GeneralPublic

class CatMesesSat(ModelBase, table=True):
    __tablename__ = "cat_meses_sat"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_meses_sat_id"
    cat_meses_sat_id: uuid.UUID = Field(primary_key=True, default=None)
    meses_sat: str = Field(default=None)
    meses_sat: str = Field(default=None)
    short_name: str = Field(default=None)
    name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: Optional[uuid.UUID]

    general_public_meses : List["GeneralPublic"] = Relationship(back_populates="link_general_public_meses")