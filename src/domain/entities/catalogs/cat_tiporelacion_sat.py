from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase

import uuid


class CatTiporelacionSat(ModelBase, table=True):
    __tablename__ = "cat_tiporelacion_sat"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    cat_tiporelacion_sat_id: uuid.UUID = Field(primary_key=True, default=None)
    tiporelacion_sat: str = Field(default=None)
    description: str = Field(default=None)
    object_status_id: Optional[uuid.UUID]
