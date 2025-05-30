from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
import uuid

@dataclass
class InvoiceDetailOutput:
    quantity: Decimal
    unit_price: Decimal
    discount: Decimal
    subtotal: Decimal
    iva_amount: Decimal
    iva_amount_withheld: Decimal
    ieps_amount: Decimal
    total: Decimal
    ieps_cat_taxes_id: Optional[str]
    withheld_iva_cat_taxes_id: Optional[str]
    numero_identificacion: str
    cost_center: str

@dataclass
class FixedDataOutput:
    invoice_fixed_data_id: Optional[uuid.UUID] = None
    cat_regimenfiscal_sat_id: Optional[uuid.UUID] = None
    short_name: Optional[str] = None
    invoice_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    cat_usocfdi_sat_id: Optional[uuid.UUID] = None
    rfc: Optional[str] = None
    name: Optional[str] = None
    locality: Optional[str] = None
    borough: Optional[str] = None
    state: Optional[str] = None
    street: Optional[str] = None
    neighborhood: Optional[str] = None
    usocfdi_sat: Optional[str] = None
    domicilio: Optional[str] = None
    cp: Optional[str] = ''
    outdoor_number: str = ''
    indoor_number: str = ''
    country: Optional[str] = ''
    cie_sap: str = ''
    customer_name_id: Optional[uuid.UUID] = None
    customer_address_id: Optional[uuid.UUID] = None
    formatted_folio: Optional[str] = None
    country_sat_key: Optional[str] = None
    customer_integration_id: Optional[uuid.UUID] = None
    date_sent_cancel: Optional[date] = None
    regimen_fiscal_value: Optional[str] = None


@dataclass
class InvoiceOutput:
    object_status_id: str
    date_create: datetime
    date_invoice: datetime
    date_upgrade: datetime
    iva_amount: Decimal
    ieps_amount: Decimal
    iva_amount_withheld: Decimal
    amount_retained: Decimal
    payment_condition: str
    is_electronic: bool
    days_antiquity: int
    cat_invoice_outer_id_id: Optional[str]
    date_maturity: datetime
    date_block_customer: datetime
    discount: Decimal
    cost_center: str

    invoice_details: List[InvoiceDetailOutput] = field(default_factory=list)
    invoice_fixed_data: FixedDataOutput = field(default_factory=FixedDataOutput)
