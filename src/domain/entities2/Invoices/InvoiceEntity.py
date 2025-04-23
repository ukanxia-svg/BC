from dataclasses import dataclass, field
from datetime import date
from typing import Optional
import uuid

@dataclass
class Invoices:
    invoice_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4, init=False)
    folio: Optional[str] = None
    customer_id: Optional[uuid.UUID] = None
    object_status_id: Optional[uuid.UUID] = None
    company_id: Optional[uuid.UUID] = None
    subsidiary_id: Optional[uuid.UUID] = None
    product_id: Optional[uuid.UUID] = None
    date_invoice: Optional[str] = None
    date_create: Optional[str] = None
    date_upgrade: Optional[str] = None
    subtotal: str = '0'
    total: str = '0'
    iva_amount: str = '0'
    ieps_amount: str = '0'
    amount_retained: str = '0'
    type_retained: Optional[str] = None
    iva_amount_withheld: str = '0'
    iva_cat_taxes_id: Optional[uuid.UUID] = None
    cat_metodopago_sat_id: Optional[uuid.UUID] = None
    cat_formapago_sat_id: Optional[uuid.UUID] = None
    cat_moneda_sat_id: Optional[uuid.UUID] = None
    business_area_id: Optional[uuid.UUID] = None
    observations: Optional[str] = None
    exchange_rate: Optional[str] = None
    payment_condition: Optional[str] = None
    cost_center: Optional[str] = None
    is_electronic: str = 'False'
    requesting_user: Optional[str] = None
    days_antiquity: str = '0'
    discount: Optional[str] = '0.00'
    cat_invoice_outer_id_id: Optional[uuid.UUID] = None
    cat_serie_id: Optional[uuid.UUID] = None
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    date_maturity: Optional[date] = None
    date_block_customer: Optional[date] = None
    date_printed: Optional[str] = None
    is_printed: bool = False
    cat_motivocancelacion_sat_id: Optional[uuid.UUID] = None
    cancellation_user: Optional[str] = None
    date_cancel: Optional[date] = None
    cancellation_reason: Optional[str] = None
    cat_reasons_cancellation_id: Optional[uuid.UUID] = None
    reason_cancellation_forced: Optional[str] = None
    receivable_class_id: Optional[uuid.UUID] = None
    serial_number: Optional[str] = None
    identificacion_trib: Optional[str] = None
    amount_transferred: Optional[str] = None
    retained_fee: Optional[str] = None
    balance: str = '0'