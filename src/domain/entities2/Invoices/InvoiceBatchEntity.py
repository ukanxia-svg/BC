from dataclasses import dataclass, field
from typing import Optional, List
import uuid

@dataclass
class InvoicesBatch:
    invoice_batch_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4, init=False)
    subsidiary_id: Optional[uuid.UUID] = None
    file_name: Optional[str] = None
    invoice_id: Optional[uuid.UUID] = None
    tracking_folio: Optional[float] = None
    date_batch: Optional[str] = None
    object_status_id: Optional[uuid.UUID] = None
    process_type: Optional[int] = None
    customers_short_name: Optional[str] = None
    rfc: Optional[str] = None
    observations: Optional[str] = None
    iva_tax_number: Optional[float] = None
    cost_center: Optional[str] = None
    moneda_short_name: Optional[str] = None
    formapago_sat: Optional[str] = None
    cuenta: Optional[str] = None
    ri: Optional[str] = None
    business_area_short_name: Optional[str] = None
    contract_short_name: Optional[str] = None
    exchange_rate: Optional[float] = None
    payment_invoice_name: Optional[str] = None
    invoice_type_short_name: Optional[str] = None
    invoice_subcat_short_name: Optional[str] = None
    invoice_oper_class_short_name: Optional[str] = None
    cp: Optional[str] = None
    requesting_user: Optional[str] = None
    usocfdi_sat: Optional[str] = None
    metodopago_short_name: Optional[str] = None
    serial_number: Optional[str] = None
    cuenta_mayor: Optional[str] = None
    cuenta_predial_numero: Optional[str] = None
    serie_short_name: Optional[str] = None
    related_invoice: Optional[str] = None
    tiporelacion_sat: Optional[str] = None
    related_customer: Optional[str] = None
    identificacion_trib: Optional[str] = None
    gp_year: Optional[float] = None
    gp_periodicidad_sat: Optional[float] = None
    gp_meses_sat: Optional[float] = None
    ct_rfc: Optional[str] = None
    ct_name: Optional[str] = None
    ct_regimenfiscal_sat: Optional[float] = None
    ct_cp: Optional[str] = None
    cat_metodopago_sat_id: Optional[uuid.UUID] = None
    cat_formapago_sat_id: Optional[uuid.UUID] = None
    cat_moneda_sat_id: Optional[uuid.UUID] = None
    cat_invoice_type_id: Optional[uuid.UUID] = None
    cat_invoice_subcategory_id: Optional[uuid.UUID] = None
    cat_invoice_operation_class_id: Optional[uuid.UUID] = None
    cat_payment_invoice_id: Optional[uuid.UUID] = None
    cat_usocfdi_id: Optional[uuid.UUID] = None
    cat_serie_id: Optional[uuid.UUID] = None
    cat_regimenfiscal_sat_id: Optional[uuid.UUID] = None
    cat_meses_sat_id: Optional[uuid.UUID] = None
    cat_periodicidad_sat_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    customer_integration_id: Optional[uuid.UUID] = None
    customer_name_id: Optional[uuid.UUID] = None
    customer_address_id: Optional[uuid.UUID] = None
    company_id: Optional[uuid.UUID] = None
    iva_cat_taxes_id: Optional[uuid.UUID] = None
    business_area_id: Optional[uuid.UUID] = None
    contract_id: Optional[uuid.UUID] = None
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    amount_retained: Optional[str] = None