from typing import Optional
from sqlmodel import Field
import uuid
from domain.entities.base_entity import ModelBase


class CatSansaPassengers(ModelBase, table=True):
    __tablename__ = "cat_sansa_passengers"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    cat_sansa_passenger_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str = Field(default=None, max_length=25)
    short_name: str = Field(default=None, max_length=15)
    cost_center: Optional[int] = Field(default=None)