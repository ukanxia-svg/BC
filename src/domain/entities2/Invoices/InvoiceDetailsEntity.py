from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional
import uuid

from domain.entities2.Invoices.AddendasEntity import RegistersAddendasDetails
from domain.entities2.Invoices.InvoiceCuentaTercerosEntity import InvoiceCuentaTerceros
from domain.entities2.base_class.base_class import BaseClass

@dataclass
class InvoiceDetails(BaseClass):
    invoice_detail_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4)
    invoice_cuenta_terceros: InvoiceCuentaTerceros = field(default_factory=dict)
    addendas_details: list[RegistersAddendasDetails] = field(default_factory=list)
    invoice_id: Optional[uuid.UUID] = None
    quantity: str = '0'
    unit_price: str = '0.00'
    subtotal: str = '0.00'
    taxable_base: Decimal = Decimal('0.00')
    total: str = '0.00'
    description: Optional[str] = None
    iva_amount: str = '0.00'
    ieps_amount: str = '0.00'
    fee_ieps: Decimal = 0.00
    fee_iva_withheld: Decimal = 0.00
    iva_amount_withheld: str = '0.00'
    cat_claveunidad_sat_id: Optional[uuid.UUID] = None
    cat_producto_servicio_id: Optional[uuid.UUID] = None
    ieps_cat_taxes_id: Optional[str] = None
    withheld_iva_cat_taxes_id: Optional[uuid.UUID] = None
    cuenta_predial_numero: str = ''
    objeto_impuesto: Optional[str] = None
    discount: str = '0'
    numero_identificacion: str = '0'
    cost_center: Optional[str] = None
    local_tax_factor: Optional[str] = ''
    local_tax_fee: Optional[str] = None
    local_tax_withheld: Optional[str] = None
    local_tax_transferred: Optional[str] = None
    local_tax_type: Optional[str] = ''
    iva_tax_number: Optional[str] = None
    decimals: str = '4'
    unidad_medida_m_u: Optional[str] = ''
    producto_servicio_value: Optional[str] = ''
    clave_unidad_value: Optional[str] = ''
    
