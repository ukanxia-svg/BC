from typing import Optional
import uuid

from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class TemplateContent(ModelBase, table=True):
    __tablename__ = "template_contents"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    template_content_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    template_id: Optional[uuid.UUID] = Field(default=None)
    key: Optional[str] = Field(default=None)
    value: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    object_type_id: Optional[uuid.UUID] = Field(default=None) 
