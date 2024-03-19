from typing import Optional
from sqlmodel import Field
import uuid
from domain.entities.base_entity import ModelBase

class CatSansaTripulations(ModelBase, table=True):
    __tablename__ = "cat_sansa_tripulations"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    cat_sansa_tripulation_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: Optional[str] = Field(default=None, max_length=25)
    short_name: Optional[str] = Field(default=None, max_length=15)