import uuid
import datetime
from typing import Optional
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class CatBankLink(ModelBase, table=True):
    __tablename__ = "cat_bank_link"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_bank_link_id"
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    cat_bank_link_id: uuid.UUID = Field(primary_key=True, default=None)
    description: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
