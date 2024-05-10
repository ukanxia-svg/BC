import uuid
from sqlmodel import SQLModel

class RegimenFiscalOutput(SQLModel):
    cat_regimenfiscal_sat_id: uuid.UUID|None
    regimenfiscal_sat: str|None
    short_name: str|None
    name: str|None
    long_name: str|None