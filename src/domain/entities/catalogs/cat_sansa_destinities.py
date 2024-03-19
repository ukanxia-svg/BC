from typing import Optional
from sqlmodel import Field
import uuid
from domain.entities.base_entity import ModelBase

class CatSansaDestinities(ModelBase, table=True):
    __tablename__ = "cat_sansa_destinities"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    cat_sansa_destiny_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    destinty_code: str = Field(default=None, max_length=100)
    destinity_name: str = Field(default=None, max_length=200)
    object_status_id : uuid.UUID = Field(default=None)