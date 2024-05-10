import uuid
from sqlmodel import SQLModel

from utils.ModelsResponses.cat_regimen_fiscal import RegimenFiscalOutput


class InvoiceFixedDataOutput(SQLModel):
    invoice_fixed_data_id: uuid.UUID|None
    invoice_id:uuid.UUID|None
    cat_usocfdi_sat_id:uuid.UUID|None
    customer_id:uuid.UUID|None
    short_name : str|None
    domicilio:str|None
    name : str
    rfc : str|None
    cp : str|None
    regimen_fiscal: RegimenFiscalOutput = {}