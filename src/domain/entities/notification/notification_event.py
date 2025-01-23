from typing import Optional
import uuid

from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class NotificationEvent (ModelBase, table=True):
    __tablename__ = "notification_event"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    notification_event_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    config_id: Optional[uuid.UUID] = Field(default=None)
    event: Optional[str] = Field(default=None)
    name: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)