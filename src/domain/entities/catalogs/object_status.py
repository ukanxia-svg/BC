from typing import Optional
from sqlmodel import Field

from ..base_entity import ModelBase
import uuid


class ObjectStatus(ModelBase, table=True):
    __tablename__ = "object_status"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    __primary_key_name__ = "object_status_id"
    object_status_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    cat_object_id: Optional[uuid.UUID] = Field(default=None)
    cat_status_id: uuid.UUID = Field()
