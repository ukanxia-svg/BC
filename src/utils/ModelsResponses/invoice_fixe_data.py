import uuid
from sqlmodel import SQLModel

from utils.ModelsResponses.cat_regimen_fiscal import RegimenFiscalOutput


class InvoiceFixedDataOutput(SQLModel):
    invoice_fixed_data_id: uuid.UUID
    invoice_id:uuid.UUID
    cat_usocfdi_sat_id:uuid.UUID
    customer_id:uuid.UUID
    short_name : str
    domicilio:str|None
    name : str
    rfc : str
    cp : str
    regimen_fiscal: RegimenFiscalOutput