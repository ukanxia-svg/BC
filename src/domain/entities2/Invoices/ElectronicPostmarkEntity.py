from dataclasses import dataclass, field
from typing import Optional
import uuid

@dataclass
class ElectronicPostmark:
    electronic_postmark_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4, init=False)
    document_name: Optional[str] = None
    send_date: Optional[str] = None
    last_answer_date: Optional[str] = None
    cfdi_id: Optional[uuid.UUID] = None
    cat_document_type_id: Optional[uuid.UUID] = None
    uuid_postmark: Optional[str] = None
    postmark: Optional[str] = None
    error: Optional[str] = None
    postmark_date: Optional[str] = None
    tracking_folio: Optional[str] = None
    country: Optional[str] = None
    operation_type: Optional[str] = None
    object_status_id: Optional[uuid.UUID] = None