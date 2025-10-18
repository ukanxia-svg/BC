from dataclasses import dataclass, field
from decimal import Decimal
from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4
from domain.entities2.base_class.base_class import BaseClass


@dataclass
class FlatFeeInvoicesEntity(BaseClass):
    """Entidad de dominio para la relación entre igualas y facturas"""
    
    flat_fee_id: UUID = field(default=None)
    invoice_id: UUID = field(default=None)
    
    flat_fee_invoice_id: UUID = field(default_factory=uuid4)
    
    subtotal_amount: Optional[Decimal] = field(default=Decimal("0"))
    object_status_id: Optional[UUID] = None
