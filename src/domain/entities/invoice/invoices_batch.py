from datetime import date, datetime
from typing import TYPE_CHECKING, List, Optional

from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

if TYPE_CHECKING:
    from domain.entities.invoice.invoices import Invoices
    from domain.entities.catalogs.object_status import ObjectStatus

class InvoicesBatchDetail(ModelBase, table=True):
    __tablename__ = "invoices_batch_detail"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "invoice_batch_detail_id"
    invoice_batch_detail_id: uuid.UUID = Field(primary_key=True, default=None)
    invoice_batch_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.invoices_batch.invoice_batch_id"
    )
    cat_claveunidad_sat_id: uuid.UUID = Field(default=None)
    cat_producto_servicio_id: uuid.UUID = Field(default=None)
    cantidad: Optional[float] = Field(default=None)
    precio_unitario: Optional[float] = Field(default=None)
    descuento: Optional[float] = Field(default=None)
    producto: str = Field(default=None)
    medida: str = Field(default=None)
    concepto: str = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)
    created_at: str = Field(default=None)
    updated_at: str = Field(default=None)
    invoices_batch: Optional["InvoicesBatch"] = Relationship(back_populates="batch_invoice_details")

class InvoicesBatch(ModelBase, table=True):
    __tablename__ = "invoices_batch"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_batch_id: uuid.UUID = Field(primary_key=True, default=None)
    invoice_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id"
    )
    object_status_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )
    subsidiary_id: uuid.UUID = Field(default=None)
    file_name: str = Field(default=None)
    date_batch: str = Field(default=None)
    tipo_proceso: Optional[int] = Field(default=None)
    id_cte: str = Field(default=None)
    rfc: str = Field(default=None)
    observaciones: str = Field(default=None)
    tasa_iva: str = Field(default=None)
    cc: str = Field(default=None)
    moneda: str = Field(default=None)
    forma_pago: str = Field(default=None)
    cuenta: str = Field(default=None)
    ri: str = Field(default=None)
    area: str = Field(default=None)
    contrato: str = Field(default=None)
    tipo_cambio: str = Field(default=None)
    tipo_ingreso: str = Field(default=None)
    tipo_facturacion: str = Field(default=None)
    subtipo_facturacion: str = Field(default=None)
    clase_operacion: str = Field(default=None)
    cp: str = Field(default=None)
    solicita_factura: str = Field(default=None)
    uso_cfdi: str = Field(default=None)
    metodo_pago: str = Field(default=None)
    serial_number: str = Field(default=None)
    cuenta_mayor: str = Field(default=None)
    cuenta_predial: str = Field(default=None)
    serie: str = Field(default=None)
    tasa_iva_retenido: str = Field(default=None)
    invoice_relacionada: str = Field(default=None)
    tipo_relacion: str = Field(default=None)
    referencia_cliente: str = Field(default=None)
    num_reg_id_trib: str = Field(default=None)
    tasa_ieps: str = Field(default=None)
    io_year: str = Field(default=None)
    io_periodicidad: str = Field(default=None)
    io_month: str = Field(default=None)
    rfc_ca: str = Field(default=None)
    razon_social_ca: str = Field(default=None)
    regimen_fiscal_ca: str = Field(default=None)
    cat_metodopago_sat_id: uuid.UUID = Field(default=None)
    cat_formapago_sat_id: uuid.UUID = Field(default=None)
    cat_moneda_sat_id: uuid.UUID = Field(default=None)
    cat_invoice_type_id: uuid.UUID = Field(default=None)
    cat_invoice_subcategory_id: uuid.UUID = Field(default=None)
    cat_invoice_operation_class_id: uuid.UUID = Field(default=None)
    cat_payment_invoice_id: uuid.UUID = Field(default=None)
    cat_usocfdi_id: uuid.UUID = Field(default=None)
    cat_serie_id: uuid.UUID = Field(default=None)
    cat_regimenfiscal_sat_id: uuid.UUID = Field(default=None)
    cat_meses_sat_id: uuid.UUID = Field(default=None)
    cat_periodicidad_sat_id: uuid.UUID = Field(default=None)
    customer_id: uuid.UUID = Field(default=None)
    customer_integration_id: uuid.UUID = Field(default=None)
    customer_name_id: uuid.UUID = Field(default=None)
    customer_address_id: uuid.UUID = Field(default=None)
    company_id: uuid.UUID = Field(default=None)
    iva_cat_taxes_id: uuid.UUID = Field(default=None)
    business_area_id: uuid.UUID = Field(default=None)
    contract_id: uuid.UUID = Field(default=None)
    cp_ca: str = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)
    created_at: str = Field(default=None)
    updated_at: str = Field(default=None)
    batch_invoice_details: List["InvoicesBatchDetail"] = Relationship(
        back_populates="invoices_batch"
    )
