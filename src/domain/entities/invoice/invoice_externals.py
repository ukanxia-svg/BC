from datetime import datetime
from typing import TYPE_CHECKING, List

from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

class InvoicesExternals(ModelBase, table=True):
    __tablename__ = "invoices_externals_data"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    system_id: uuid.UUID = Field(primary_key=True, default=None)

class HeaderInvoicesExternal(ModelBase, table=True):
    __tablename__ = "header_invoice_data"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    header_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    ri_emisor: int = Field(default=None)
    cliente_id: uuid.UUID = Field(default=None)
    direccion_id: uuid.UUID = Field(default=None)
    razonsocial_id: uuid.UUID = Field(default=None)
    observaciones: str = Field(default=None)
    usocfdi_id: uuid.UUID = Field(default=None)
    regimenfiscal_id: uuid.UUID = Field(default=None)
    metodopago_id: uuid.UUID = Field(default=None)
    formapago_id: uuid.UUID = Field(default=None)
    centrocostos: str = Field(default=None)
    igYear: int = Field(default=None)
    igPeriodicidad_id: uuid.UUID = Field(default=None)
    igMonth_id: uuid.UUID = Field(default=None)
    areanegocio_id: uuid.UUID = Field(default=None)
    contrato_id: uuid.UUID = Field(default=None)
    usuarioSol: str = Field(default=None)
    tasaIva_id: uuid.UUID = Field(default=None)
    poliza_id: uuid.UUID = Field(default=None)

class DetailInvoicesExternal(ModelBase, table=True):
    __tablename__ = "detail_invoice_data"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    detail_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    concepto: str = Field(default=None)
    cantidad: int = Field(default=None)
    preciounitario: float = Field(default=None)
    descuento: float = Field(default=None)
    producto_id: uuid.UUID = Field(default=None)
    medida_id: uuid.UUID = Field(default=None)
    centrocostos: float = Field(default=None)
    tasaIeps_id: uuid.UUID = Field(default=None)
    caRfc: str = Field(default=None)
    caRazonsocial: str = Field(default=None)
    caRegimenfiscal: uuid.UUID = Field(default=None)
    caCp: float = Field(default=None)

class RelationInvoicesExternal(ModelBase, table=True):
    __tablename__ = "relation_invoice_data"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    relation_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    retationtype_id: uuid.UUID = Field(default=None)
