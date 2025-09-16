from typing import TYPE_CHECKING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoices import Invoices
    from src.domain.entities.invoice.invoice_cuenta_terceros import InvoiceCuentaTerceros
    from src.domain.entities.invoice.flight_plan import FlightPlan
    from domain.entities.catalogs.cat_productos_servicios_sat import CatProductosServiciosSat
    from domain.entities.addendas.addendas import RegistersAddendasDetails

class InvoiceDetails(ModelBase, table=True):
    __tablename__ = "invoice_details"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_detail_id: uuid.UUID = Field(primary_key=True, default=None)
    invoice_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id")
    quantity: str = Field(default='0')
    unit_price: str = Field(default='0.00')
    subtotal: str = Field(default='0.00')
    total: str = Field(default='0.00')
    description: str = Field(default=None)
    iva_amount: str = Field(default='0.00')
    ieps_amount: str = Field(default='0.00')
    iva_amount_withheld: str = Field(default='0.00')
    cat_claveunidad_sat_id: uuid.UUID = Field(default=None)
    cat_producto_servicio_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_productos_servicios_sat.cat_producto_servicio_id")
    ieps_cat_taxes_id: str = Field(default=None)
    withheld_iva_cat_taxes_id: uuid.UUID = Field(default=None)
    cuenta_predial_numero: str = Field(default='')
    objeto_impuesto: str = Field(default=None)
    discount: str = Field(default='0')
    numero_identificacion: str = Field(default='0')
    cost_center: str = Field(default=None)
    local_tax_factor: str = Field(default=None)
    local_tax_fee: str = Field(default=None)
    local_tax_withheld: str = Field(default=None)
    local_tax_transferred: str = Field(default=None)
    external_id : str = Field(default=None)

    invoice_data_detail: "Invoices" = Relationship(back_populates="link_invoices_detail")
    productos_servicios: "CatProductosServiciosSat" = Relationship(back_populates="link_productos_servicios")
    link_invoices_cuenta_terceos_detail: list["InvoiceCuentaTerceros"] = Relationship(back_populates="invoice_cuenta_terceros_detail")
    link_invoice_detai_flight_plan: list["FlightPlan"] = Relationship(back_populates="invoice_detail_data_flight_plan")
    link_addenda_details_invoice: list["RegistersAddendasDetails"] = Relationship(back_populates="addenda_details_invoice")