from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase

import uuid


class RegimenfiscalUsocfdiSat(ModelBase, table=True):
    __tablename__ = "regimenfiscal_usocfdi_sat"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    __primary_key_name__ = "regimenfiscal_usocfdi_sat_id"
    regimenfiscal_usocfdi_sat_id: uuid.UUID = Field(primary_key=True, default=None)
    cat_regimenfiscal_sat_id: Optional[uuid.UUID]
    cat_usocfdi_sat_id: Optional[uuid.UUID]
    object_status_id: Optional[uuid.UUID]
    short_name: str = Field(default=None)
    name: str = Field(default=None)
    long_name: str = Field(default=None)
