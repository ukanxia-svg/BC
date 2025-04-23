from dataclasses import dataclass, field
from typing import Optional
import uuid

@dataclass
class InvoiceClassification:
    invoice_classification_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4, init=False)
    invoice_id: Optional[uuid.UUID] = None
    cat_invoice_type_id: Optional[uuid.UUID] = None
    cat_invoice_subcategory_id: Optional[uuid.UUID] = None
    cat_invoice_operation_class_id: Optional[uuid.UUID] = None
    cat_payment_invoice_id: Optional[uuid.UUID] = None
    created_by: Optional[str] = None
    updated_by: Optional[str] = None