import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field

from domain.utils.constants import SCHEMA_BILLING

from ..base_entity import ModelBase

aux = Field(default_factory=uuid.uuid4, primary_key=True)

aux2 = ".object_status.object_status_id"


class PaymentSupplement(ModelBase, table=True):
    __tablename__ = "payment_supplement"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "payment_supplement_id"
    payment_supplement_id: uuid.UUID = aux
    payment_supplement_data_banking_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment_supplement_data_banking.payment_supplement_data_banking_id",
    )
    folio: str = Field(max_length=100)
    subsidiary_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id"
    )
    payment_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment.payment_id"
    )
    object_status_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}{aux2}"
    )
    payment_supplement_year: int = Field(default=None)
    payment_operation_number: str = Field(max_length=100)
    payment_amount: float = Field(default=None)
    payment_exchange_rate: float = Field(default=None)
    payment_currency: str = Field(max_length=10)
    cat_moneda_sat_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_moneda_sat.cat_moneda_sat_id"
    )
    payment_forma_pago: str = Field(max_length=10)
    cat_formapago_sat_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_formapago_sat.cat_formapago_sat_id"
    )
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime] = Field(default=None)
