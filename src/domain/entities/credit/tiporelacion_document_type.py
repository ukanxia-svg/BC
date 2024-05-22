from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

class TiporelacionDocumentType(ModelBase, table=True):
    __tablename__ = "tiporelacion_document_type"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    tiporelacion_document_type_id: uuid.UUID = Field(primary_key=True, default=None)
    cat_document_type_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_documents_type.cat_document_type_id"
    )
    cat_tiporelacion_sat_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_tiporelacion_sat.cat_tiporelacion_sat_id"
    )
    object_status_id: uuid.UUID = Field(default=None)