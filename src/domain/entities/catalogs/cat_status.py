from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
import uuid


class CatStatus(ModelBase, table=True):
    __tablename__ = "cat_status"
    __table_args__ = {"schema": "BILLING-COLLECT", "extend_existing": True}
    __primary_key_name__ = "cat_status_id"
    cat_status_id: uuid.UUID = Field(default=None, primary_key=True)
    name: str
