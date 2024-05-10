import uuid
from sqlmodel import SQLModel

class InvoiceDetailsOutput(SQLModel):
    invoice_detail_id: uuid.UUID|None
    quantity: float|None
    unit_price: float|None
    subtotal: float|None
    total: float|None