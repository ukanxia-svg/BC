import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field

from domain.utils.constants import SCHEMA_BILLING

from ..base_entity import ModelBase

aux = Field(default_factory=uuid.uuid4, primary_key=True)

class PaymentSupplementDoctoRel(ModelBase, table=True):
    __tablename__ = "payment_supplement_docto_rel"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "payment_supplement_docto_rel_id"
    payment_supplement_docto_rel_id: uuid.UUID = aux
    payment_supplement_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment_supplement.payment_supplement_id"
    )
    payment_supplement_complement_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment_supplement_complement.payment_supplement_complement_id"
    )
    payment_supplement_tax_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment_supplement_taxes.payment_supplement_tax_id"
    )
    invoice_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id"
    )
    folio: str = Field(max_length=100)
    serie: str = Field(max_length=100)
    objeto_impuesto: str = Field(max_length=50)
    equivalencia: float = Field(default=None)
    importe_saldo_insoluto: float = Field(default=None)
    importe_pagado: float = Field(default=None)
    importe_saldo_anterior: float = Field(default=None)
    parcialidad: int = Field(default=None)
    metodo_pago: str = Field(max_length=10)
    cat_metodopago_sat_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_metodopago_sat.cat_metodopago_sat_id"
    )
    moneda: str = Field(max_length=10)
    cat_moneda_sat_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_moneda_sat.cat_moneda_sat_id"
    )
    uuid_docto_rel: str = Field(max_length=100)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime] = Field(default=None)