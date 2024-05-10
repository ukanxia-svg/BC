

import uuid

from sqlmodel import SQLModel


class CatFormaPagoOutput(SQLModel):
    cat_formapago_sat_id: uuid.UUID|None
    formapago_sat: str|None
    name: str|None
    short_name: str|None
    long_name: str|None
    object_status_id: uuid.UUID|None