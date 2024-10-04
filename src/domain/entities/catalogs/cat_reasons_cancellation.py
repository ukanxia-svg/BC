
from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

class CatReasonsCancellation(ModelBase, table=True):
    __tablename__ = "cat_reasons_cancellation"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_reasons_cancellation_id: uuid.UUID = Field(primary_key=True, default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    name: Optional[str] = Field(default=None)

class ReasonsCancellationSubsidiary(ModelBase, table=True):
    __tablename__ = "reasons_cancellation_subsidiary"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    reasons_cancellation_subsidiary_id: uuid.UUID = Field(primary_key=True, default=None)
    cat_reasons_cancellation_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_reasons_cancellation.cat_reasons_cancellation_id"
    )
    cat_document_type_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_documents_type.cat_document_type_id"
    )
    subsidiary_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id"
    )
    object_status_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )