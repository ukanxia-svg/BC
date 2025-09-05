from dataclasses import dataclass
from typing import Optional
from decimal import Decimal
from uuid import UUID
from domain.entities2.base_class.base_class import BaseClass


@dataclass
class OtherIncomeInvoice(BaseClass):
    other_income_invoice_id: UUID = None
    invoice_id: UUID = None
    other_income_detail_id: UUID = None
    subtotal: Optional[Decimal] = None
    object_status_id: Optional[UUID] = None
    external_id: Optional[str] = None