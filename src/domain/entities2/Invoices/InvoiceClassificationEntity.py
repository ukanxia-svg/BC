from dataclasses import dataclass, field
from typing import Optional
import uuid

from domain.entities2.base_class.base_class import BaseClass

@dataclass
class InvoiceClassification(BaseClass):
    invoice_classification_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4)
    invoice_id: Optional[uuid.UUID] = None
    cat_invoice_type_id: Optional[uuid.UUID] = None
    cat_invoice_subcategory_id: Optional[uuid.UUID] = None
    cat_invoice_operation_class_id: Optional[uuid.UUID] = None
    cat_payment_invoice_id: Optional[uuid.UUID] = None