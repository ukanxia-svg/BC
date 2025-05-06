from dataclasses import dataclass, field
from typing import Optional
import uuid

from domain.entities2.base_class.base_class import BaseClass

@dataclass
class ContractInvoice(BaseClass):
    contract_invoice_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4)
    invoice_id: Optional[uuid.UUID] = None
    contract_id: Optional[uuid.UUID] = None
    percentage: Optional[int] = None
    total_amount: Optional[float] = None
    subtotal_amount: Optional[float] = None
    object_status_id: Optional[uuid.UUID] = None