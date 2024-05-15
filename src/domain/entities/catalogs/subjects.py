from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
import uuid
from domain.utils.constants import SCHEMA_BILLING

class Subjects(ModelBase, table=True):
    __tablename__ = "subjects"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    subject_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: Optional[uuid.UUID]