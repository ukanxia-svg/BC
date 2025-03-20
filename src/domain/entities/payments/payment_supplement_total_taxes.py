import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field

from domain.utils.constants import SCHEMA_BILLING

from ..base_entity import ModelBase

aux = Field(default_factory=uuid.uuid4, primary_key=True)

class PaymentSupplementTotalTaxes(ModelBase, table=True):
    __tablename__ = "payment_supplement_total_taxes"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "payment_supplement_total_taxes_id"
    payment_supplement_total_taxes_id: uuid.UUID = aux
    payment_supplement_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment_supplement.payment_supplement_id"
    )
    total_base_iva_exento: float = Field(default=None)
    total_impuesto_iva_cero: float = Field(default=None)
    total_base_iva_cero: float = Field(default=None)
    total_impuesto_iva_8: float = Field(default=None)
    total_base_iva_8: float = Field(default=None)
    total_impuesto_iva_16: float = Field(default=None)
    total_base_iva_16: float = Field(default=None)
    total_retenciones_ieps: float = Field(default=None)
    total_retenciones_isr: float = Field(default=None)
    total_retenciones_iva: float = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime] = Field(default=None)