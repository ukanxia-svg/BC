from dataclasses import dataclass, field
from datetime import date
from typing import Optional
import uuid

@dataclass
class InvoiceFixData:
    invoice_fixed_data_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4, init=False)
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
    cp: Optional[str] = None
    outdoor_number: str = ''
    indoor_number: str = ''
    country: Optional[str] = None
    cie_sap: str = ''
    customer_name_id: Optional[uuid.UUID] = None
    customer_address_id: Optional[uuid.UUID] = None
    formatted_folio: Optional[str] = None
    country_sat_key: Optional[str] = None
    customer_integration_id: Optional[uuid.UUID] = None
    date_sent_cancel: Optional[date] = None