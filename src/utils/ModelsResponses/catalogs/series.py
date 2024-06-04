from typing import Optional
import uuid

from sqlmodel import SQLModel

class SeriesResponseForInvoices(SQLModel):
    cat_serie_id: uuid.UUID
    name: str|None
    is_electronic: bool
    cat_document_type_id: Optional[uuid.UUID]
    object_status_id: Optional[uuid.UUID]