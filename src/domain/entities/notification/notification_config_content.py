from typing import Optional
import uuid

from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class NotificationConfigContent (ModelBase, table=True):
    __tablename__ = "notification_config_content"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    config_content_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    config_id: Optional[uuid.UUID] = Field(default=None, foreign_key="notification_configurations.config_id")
    account_id: Optional[uuid.UUID] = Field(default=None, foreign_key="accounts.account_id")
    template_content_id: Optional[uuid.UUID] = Field(default=None, foreign_key="template_contents.template_content_id")
    value: Optional[str] = Field(default=None)