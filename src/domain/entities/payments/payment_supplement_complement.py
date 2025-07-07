import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field

from domain.utils.constants import SCHEMA_BILLING

from ..base_entity import ModelBase

aux = Field(default_factory=uuid.uuid4, primary_key=True)

class PaymentSupplementComplement(ModelBase, table=True):
    __tablename__ = "payment_supplement_complement"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "payment_supplement_complement_id"
    payment_supplement_complement_id: uuid.UUID = aux
    payment_supplement_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment_supplement.payment_supplement_id"
    )
    payment_supplement_data_banking_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment_supplement_data_banking.payment_supplement_data_banking_id"
    )
    payment_supplement_tax_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment_supplement_taxes.payment_supplement_tax_id"
    )
    payment_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment.payment_id"
    )
    payment_forma_pago: str = Field(max_length=10)
    cat_formapago_sat_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_formapago_sat.cat_formapago_sat_id"
    )
    pago_fecha_pago: datetime = Field(default=None)
    payment_currency: str = Field(max_length=10)
    payment_exchange_rate: str = Field(max_length=5)
    payment_pago_monto: float = Field(default=None)
    payment_operation_number: str = Field(max_length=100)
    payment_objeto_imp_dr: str = Field(max_length=100)
    pay_id: int = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime] = Field(default=None)