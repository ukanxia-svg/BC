from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid


class CatSansaRates(ModelBase, table=True):
    __tablename__ = "cat_sansa_rates"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_sansa_rate_id"
    cat_sansa_rate_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    flight_hour: int = Field(default=None)
    hour_delay: int = Field(default=None)
    discount: int = Field(default=None)
    luggage: int = Field(default=None)
    weight: int = Field(default=None)
    overnight: int = Field(default=None)
    cat_moneda_sat_id: Optional[uuid.UUID]
    object_status_id: Optional[uuid.UUID]
