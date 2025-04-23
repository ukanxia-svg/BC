from dataclasses import dataclass, field
from typing import Optional
import uuid

@dataclass
class ContractInvoice:
    contract_invoice_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4, init=False)
    invoice_id: Optional[uuid.UUID] = None
    contract_id: Optional[uuid.UUID] = None
    percentage: Optional[int] = None
    total_amount: Optional[float] = None
    subtotal_amount: Optional[float] = None
    object_status_id: Optional[uuid.UUID] = None