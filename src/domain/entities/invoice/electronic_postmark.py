from typing import TYPE_CHECKING, Optional, List

from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid


class ElectronicPostmark(ModelBase, table=True):
    __tablename__ = "electronic_postmark"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    electronic_postmark_id: uuid.UUID = Field(primary_key=True, default=None)
    document_name: str = Field(default=None)
    send_date: str = Field(default=None)
    last_answer_date: str | None = Field(default=None)
    cfdi_id: uuid.UUID = Field(default=None)
    cat_document_type_id: uuid.UUID | None= Field(default=None)
    uuid_postmark: str = Field(default=None)
    postmark: str = Field(default=None)
    error: str | None= Field(default=None)
    postmark_backup_id: uuid.UUID = Field(default=None)
    postmark_date: str = Field(default=None)
    tracking_folio: str = Field(default=None)
    country: str = Field(default=None)
    operation_type: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
