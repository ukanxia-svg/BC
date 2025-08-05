from typing import Optional
import uuid
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class NotificationConfigAccount(ModelBase, table=True):
    __tablename__ = "notification_config_accounts"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}

    config_id: uuid.UUID = Field(foreign_key=f"{SCHEMA_BILLING}.notification_configurations.config_id", primary_key=True)
    account_id: uuid.UUID = Field(foreign_key=f"{SCHEMA_BILLING}.accounts.account_id", primary_key=True)
    template_id: uuid.UUID = Field(foreign_key=f"{SCHEMA_BILLING}.notification_templates.template_id", primary_key=True)

    created_by: Optional[str] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    created_at: Optional[str] = Field(default=None)  
    updated_at: Optional[str] = Field(default=None)
