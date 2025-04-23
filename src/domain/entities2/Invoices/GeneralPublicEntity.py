from dataclasses import dataclass, field
from typing import Optional
import uuid

@dataclass
class GeneralPublic:
    general_public_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4, init=False)
    document_id: Optional[uuid.UUID] = None
    cat_meses_sat_id: Optional[uuid.UUID] = None
    cat_periodicidad_sat_id: Optional[uuid.UUID] = None
    year: Optional[str] = None
    cat_document_type_id: Optional[uuid.UUID] = None