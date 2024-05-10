import uuid
from sqlmodel import SQLModel


class CompanyOutput(SQLModel):
    company_id: uuid.UUID|None
    name: str|None
    short_name: str|None
    long_name: str|None
    society: str|None
    zip_code: str|None
    issuing_company_id: str|None
    ri: str|None