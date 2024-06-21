from ..base_entity import ModelBase
from sqlmodel import Field
import uuid
from domain.utils.constants import SCHEMA_BILLING


class GeneralPublic(ModelBase, table=True):
    __tablename__ = "general_public"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    general_public_id: uuid.UUID = Field(primary_key=True, default=None)
    document_id: uuid.UUID = Field(default=None)
    cat_meses_sat_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_meses_sat.cat_meses_sat_id"
    )
    cat_periodicidad_sat_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_periodicidad_sat.cat_periodicidad_sat_id",
    )
    year: str = Field(default=None)
    short_name: str = Field(default=None)
    name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    cat_document_type_id: uuid.UUID = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)
