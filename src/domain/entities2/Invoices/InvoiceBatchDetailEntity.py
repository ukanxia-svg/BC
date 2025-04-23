from dataclasses import dataclass, field
from typing import Optional
import uuid

@dataclass
class InvoicesBatchDetail:
    invoice_batch_detail_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4, init=False)
    invoice_batch_id: Optional[uuid.UUID] = None
    process_type: Optional[int] = None
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    subtotal: Optional[float] = None
    total: Optional[float] = None
    description: Optional[str] = None
    iva_amount: Optional[float] = None
    ieps_amount: Optional[float] = None
    iva_amount_withheld: Optional[float] = None
    claveunidad_sat: Optional[str] = None
    cat_producto_servicio: Optional[str] = None
    ieps_tax_number: Optional[float] = None
    withheld_iva_tax_number: Optional[float] = None
    cuenta_predial_numero: Optional[str] = None
    objeto_impuesto: Optional[str] = None
    discount: Optional[float] = None
    numero_identificacion: Optional[float] = None
    cost_center: Optional[float] = None
    cat_claveunidad_sat_id: Optional[uuid.UUID] = None
    cat_producto_servicio_id: Optional[uuid.UUID] = None
    ieps_cat_taxes_id: Optional[uuid.UUID] = None
    withheld_iva_cat_taxes_id: Optional[uuid.UUID] = None
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    local_tax_factor: Optional[str] = None
    local_tax_fee: Optional[str] = None
    local_tax_type: Optional[str] = None