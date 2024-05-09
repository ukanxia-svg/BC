from typing import Optional
from sqlmodel import Field

from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid


class ObjectStatus(ModelBase, table=True):
    __tablename__ = "object_status"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "object_status_id"
    object_status_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    cat_object_id: Optional[uuid.UUID] = Field(default=None,  primary_key=True)
    cat_status_id: uuid.UUID = Field()
