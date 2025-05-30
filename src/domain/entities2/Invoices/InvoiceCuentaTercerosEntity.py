from dataclasses import dataclass, field
from typing import Optional, List
import uuid

from domain.entities2.base_class.base_class import BaseClass

@dataclass
class InvoiceCuentaTerceros(BaseClass):
    invoice_cuenta_terceros_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4)
    invoice_id: Optional[uuid.UUID] = None
    invoice_detail_id: Optional[uuid.UUID] = None
    cat_regimenfiscal_sat_id: Optional[uuid.UUID] = None
    rfc: Optional[str] = None
    name: Optional[str] = None
    cp: Optional[str] = None
    address: Optional[str] = None
    regimenfiscal_sat: Optional[str] = ''