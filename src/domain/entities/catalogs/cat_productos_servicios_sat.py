from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase, mexico_current_time
from datetime import datetime

import uuid


class CatProductosServiciosSat(ModelBase, table=True):
    __tablename__ = "cat_productos_servicios_sat"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    cat_producto_servicio_id: uuid.UUID = Field(primary_key=True, default=None)
    cat_producto_servicio: str = Field(default=None)
    descripcion: str = Field(default=None)
    iva_trasladado: str = Field(default=None)
    ieps_trasladado: str = Field(default=None)
    fecha_vigencia_inicio: Optional[datetime] = Field(
        default_factory=mexico_current_time
    )
    fecha_vigencia_fin: Optional[datetime] = Field(default_factory=mexico_current_time)
    palabras_similares: str = Field(default=None)
    object_status_id: Optional[uuid.UUID]
