from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid


class CatSansaDestinities(ModelBase, table=True):
    __tablename__ = "cat_sansa_destinities"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_sansa_destiny_id"
    cat_sansa_destiny_id: uuid.UUID = Field(primary_key=True, default=None)
    destiny_code: str = Field(default=None)
    destiny_name: str = Field(default=None)
    object_status_id: Optional[uuid.UUID]
