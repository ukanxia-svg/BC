from typing import TYPE_CHECKING, List, Optional, ForwardRef
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

if TYPE_CHECKING:
    from domain.entities.invoice.invoices import Invoices
else:
    Invoices = ForwardRef('Invoices')

class CatMetodoPagoSat(ModelBase, table=True):
    __tablename__ = "cat_metodopago_sat"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_metodopago_sat_id"
    cat_metodopago_sat_id: uuid.UUID = Field(default=None, primary_key=True)
    metodopago_sat: str = Field(max_length=252)
    name: str = Field(max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    long_name: Optional[str] = Field(default=None, max_length=252)
    object_status_id: Optional[uuid.UUID]

    link_metodo_de_pagos: Optional[ForwardRef("Invoices")] = Relationship(
        back_populates="metodo_pago"
    )
