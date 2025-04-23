from dataclasses import dataclass, field
from typing import Optional, List
import uuid

@dataclass
class InvoiceCuentaTerceros:
    invoice_cuenta_terceros_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4, init=False)
    invoice_id: Optional[uuid.UUID] = None
    invoice_detail_id: Optional[uuid.UUID] = None
    cat_regimenfiscal_sat_id: Optional[uuid.UUID] = None
    rfc: Optional[str] = None
    name: Optional[str] = None
    cp: Optional[str] = None
    address: Optional[str] = None