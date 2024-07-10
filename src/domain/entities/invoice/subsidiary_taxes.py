from typing import Optional
import uuid
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class SubsidiaryTaxes(ModelBase, table=True):
    __tablename__ = "subsidiary_taxes"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "subsidiary_tax_id"
    subsidiary_tax_id: uuid.UUID = Field(default=None, primary_key=True)
    subsidiary_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id"    
    )
    cat_tax_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_taxes.cat_tax_id"
    )
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )