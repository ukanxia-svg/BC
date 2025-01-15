from typing import Optional
import uuid

from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class NotificationTemplate (ModelBase, table = True):
    __tablename__ = "notification_templates"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    template_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    service_account_id: Optional[uuid.UUID] = Field(default=None)
    name: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)