from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional
import uuid

from domain.entities2.base_class.base_class import BaseClass

@dataclass
class ContractInvoice(BaseClass):
    contract_invoice_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4)
    invoice_id: Optional[uuid.UUID] = None
    contract_id: Optional[uuid.UUID] = None
    percentage: Optional[Decimal] = None
    total_amount: Optional[Decimal] = None
    subtotal_amount: Optional[Decimal] = None
    object_status_id: Optional[uuid.UUID] = None