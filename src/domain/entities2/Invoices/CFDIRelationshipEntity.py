from dataclasses import dataclass, field
from typing import Optional
import uuid
import datetime

from domain.entities2.base_class.base_class import BaseClass
from domain.utils.status_enums import Generico

@dataclass
class CfdisRelationship(BaseClass):
    cfdi_relationship_id: Optional[uuid.UUID] = field(default=None)
    document_id: Optional[uuid.UUID] = field(default=None)
    related_document_id: Optional[uuid.UUID] = field(default=None)
    cat_document_type_id: Optional[uuid.UUID] = field(default=None)
    date: Optional[datetime.datetime] = field(default=None)
    cat_tiporelacion_sat_id: Optional[uuid.UUID] = field(default=None)
    object_status_id: Optional[uuid.UUID] = field(default_factory=Generico.ACTIVO.value)
    is_cancellation: bool = field(default=False)
