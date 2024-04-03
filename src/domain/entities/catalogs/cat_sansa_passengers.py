from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid


class CatSansaPassengers(ModelBase, table=True):
    __tablename__ = "cat_sansa_passengers"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_sansa_passenger_id"
    cat_sansa_passenger_id: uuid.UUID = Field(default=None, primary_key=True)
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    cost_center: Optional[int] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
