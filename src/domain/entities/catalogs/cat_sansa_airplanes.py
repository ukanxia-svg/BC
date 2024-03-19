from sqlmodel import Field
import uuid
from domain.entities.base_entity import ModelBase

class CatSansaAirplanes(ModelBase, table=True):
    __tablename__ = "cat_sansa_airplanes"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    cat_sansa_airplane_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str = Field(default=None)
    register: str = Field(default=None)
    fitted_maximum: str = Field(default=None)
    cost_center: str = Field(default=None)
    cat_sansa_tripulation_id : uuid.UUID = Field(default=None, foreign_key="billing-collect.cat_sansa_tripulations.cat_sansa_tripulation_id")
    cat_sansa_tripulation_id : uuid.UUID = Field(default=None, foreign_key="billing-collect.cat_sansa_rates.cat_sansa_rate_id")
    object_status_id : uuid.UUID = Field(default=None)