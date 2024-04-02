from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase

import uuid


class CatUsocfdiSat(ModelBase, table=True):
    __tablename__ = "cat_usocfdi_sat"
    __table_args__ = {"schema": "BILLING-COLLECT", "extend_existing": True}
    __primary_key_name__ = "cat_usocfdi_sat_id"
    cat_usocfdi_sat_id: uuid.UUID = Field(primary_key=True, default=None)
    usocfdi_sat: str = Field(default=None)
    name: str = Field(max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    long_name: Optional[str] = Field(default=None, max_length=252)
    object_status_id: Optional[uuid.UUID]
