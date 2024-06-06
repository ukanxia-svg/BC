import uuid
from sqlmodel import SQLModel
from utils.ModelsResponses.catalogs.series import SeriesResponseForInvoices


class CompanyResponseForInvoice(SQLModel):
    company_id: uuid.UUID|None
    name: str|None
    object_status_id: uuid.UUID|None