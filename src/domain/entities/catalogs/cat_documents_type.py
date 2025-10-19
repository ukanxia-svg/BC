from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
from pydantic import BaseModel
import uuid


class CatDocumentsType(ModelBase, table=True):
    __tablename__ = "cat_documents_type"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_document_type_id"
    cat_document_type_id: uuid.UUID = Field(default=None, primary_key=True)
    name: str = Field(max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    long_name: Optional[str] = Field(default=None, max_length=252)
    object_status_id: Optional[uuid.UUID]

class GeneralDocument(BaseModel):
    document_ids: Optional[list] = Field(default=None)
    cat_document_type_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
