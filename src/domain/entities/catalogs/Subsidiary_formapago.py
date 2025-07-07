from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid
 
 
class SubsidiaryFormaPago(ModelBase, table=True):
    __tablename__ = "subsidiary_formapago"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "subsidiary_formapago_id"
    subsidiary_formapago_id: uuid.UUID = Field(primary_key=True, default=None)
    cat_formapago_sat_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_claveunidad_sat.cat_claveunidad_sat_id")
    subsidiary_id: uuid.UUID = Field( default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id")
    object_status_id: Optional[uuid.UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")