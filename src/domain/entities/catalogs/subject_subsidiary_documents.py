from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
import uuid
from domain.utils.constants import SCHEMA_BILLING

class SubjectsSubsidiaryDocuments(ModelBase, table=True):
    __tablename__ = "subject_subsidiary_documents"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    subject_subsidiary_document_id: uuid.UUID = Field(primary_key=True, default=None)
    subject_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subjects.subject_id")
    cat_document_type_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_documents_type.cat_document_type_id")
    subsidiary_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id")
    object_status_id: Optional[uuid.UUID]