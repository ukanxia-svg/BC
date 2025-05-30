from dataclasses import dataclass, field
from typing import Optional
import uuid

from domain.entities2.base_class.base_class import BaseClass

@dataclass
class GeneralPublic(BaseClass):
    general_public_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4)
    document_id: Optional[uuid.UUID] = None
    cat_meses_sat_id: Optional[uuid.UUID] = None
    cat_periodicidad_sat_id: Optional[uuid.UUID] = None
    year: Optional[str] = None
    cat_document_type_id: Optional[uuid.UUID] = None