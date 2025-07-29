from typing import Optional
import uuid

from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class NotificationConfig (ModelBase, table=True):
    __tablename__ = "notification_configurations"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    config_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    cat_domain_id: Optional[uuid.UUID] = Field(default=None)
    workflow_name: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    # template_id: Optional[uuid.UUID] = Field(default=None)
    distribution_list_id:Optional[uuid.UUID] = Field(default=None) 
    # account_id: Optional[uuid.UUID] = Field(default=None) 

