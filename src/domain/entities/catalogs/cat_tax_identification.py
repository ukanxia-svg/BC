from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

class CatTaxIdentification(ModelBase, table=True):
    __tablename__ = "cat_tax_identification_key"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_tax_identification_key_id"
    cat_tax_identification_key_id: uuid.UUID = Field(primary_key=True, default=None)
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    format: Optional[str] = Field(default=None)
    format_generic: Optional[str] = Field(default=None)
    format_generic_international: Optional[str] = Field(default=None)