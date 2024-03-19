from sqlmodel import Field
import uuid
from domain.entities.base_entity import ModelBase

class CatSansaRates(ModelBase, table=True):
    __tablename__ = "cat_sansa_rates"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    cat_sansa_rate_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    flight_hour: str = Field(default=None)
    hour_delay: str = Field(default=None)
    discount: str = Field(default=None)
    luggage: str = Field(default=None)
    weight: str = Field(default=None)
    overnight: str = Field(default=None)
    cat_moneda_sat_id : uuid.UUID = Field(default=None, foreign_key="billing-collect.cat_sansa_airplanes.cat_sansa_airplane_id")
    object_status_id : uuid.UUID = Field(default=None)