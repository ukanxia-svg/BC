from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
import uuid


class CatStatus(ModelBase, table=True):
    __tablename__ = "cat_status"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    __primary_key_name__ = "cat_status_id"
    cat_status_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str
