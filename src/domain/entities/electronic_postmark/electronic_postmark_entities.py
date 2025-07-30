from typing import Optional
from sqlmodel import Field
from pydantic import BaseModel

class ElectronicDocumentPostmarked(BaseModel):
    electronic_postmark_id: str = Field(None, alias='electronic_postmark_id')
    document_name: str = Field(None, alias='document_name')
    send_date: str | None = Field(None, alias='send_date')
    last_answer_date: str | None= Field(None, alias='last_answer_date')
    cfdi_id: str | None= Field(None, alias='cfdi_id')
    cat_document_type_id: str | None = Field(None, alias='cat_document_type_id')
    uuid_postmark: str = Field(None, alias='uuid_postmark')
    postmark: str = Field(None, alias='postmark')
    error: str | None = Field(None, alias='error')
    postmark_backup_id: str = Field(None, alias='postmark_backup_id')
    postmark_date: str | None = Field(None, alias='postmark_date')
    tracking_folio: str = Field(None, alias='tracking_folio')
    country: str = Field(None, alias='country')
    operation_type: str = Field(None, alias='operation_type')
    folio: str | None = Field(None, alias='folio')
    serie: str | None= Field(None, alias='serie')
    document_type: str = Field(None, alias='document_type')
    formatted_folio: str | None = Field(None, alias='formatted_folio')
    object_status_id: str = Field(None, alias='object_status_id')
    request_input_id:  Optional[str] = Field(default=None, alias='request_input_id')
