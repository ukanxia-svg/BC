import uuid
from sqlmodel import SQLModel

class RegimenFiscalOutput(SQLModel):
    cat_regimenfiscal_sat_id: uuid.UUID
    regimenfiscal_sat: str
    short_name: str
    name: str
    long_name: str