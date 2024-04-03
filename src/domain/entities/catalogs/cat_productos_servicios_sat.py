from typing import TYPE_CHECKING, List, Optional
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase, mexico_current_time
from datetime import datetime
from domain.utils.constants import SCHEMA_BILLING
import uuid


if TYPE_CHECKING:
    from src.domain.entities.invoice.invoice_details import InvoiceDetails

class CatProductosServiciosSat(ModelBase, table=True):
    __tablename__ = "cat_productos_servicios_sat"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_producto_servicio_id"
    cat_producto_servicio_id: uuid.UUID = Field(primary_key=True, default=None)
    cat_producto_servicio: str = Field(default=None)
    descripcion: str = Field(default=None)
    iva_trasladado: str = Field(default=None)
    ieps_trasladado: str = Field(default=None) 
    palabras_similares: str = Field(default=None)
    object_status_id: Optional[uuid.UUID]

    link_invoice_detail_producto_servicio: List["InvoiceDetails"] = Relationship(back_populates="invoice_detail_producto_servicio")
