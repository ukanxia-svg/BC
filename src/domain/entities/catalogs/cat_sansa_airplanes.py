from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase

import uuid


class CatSansaAirplanes(ModelBase, table=True):
    __tablename__ = "cat_sansa_airplanes"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    __primary_key_name__ = "cat_sansa_airplane_id"
    cat_sansa_airplane_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    register: str = Field(default=None)
    fitted_maximum: int = Field(default=None)
    cost_center: int = Field(default=None)
    cat_sansa_tripulation_id: Optional[uuid.UUID]
    cat_sansa_rate_id: Optional[uuid.UUID]
    object_status_id: Optional[uuid.UUID]
