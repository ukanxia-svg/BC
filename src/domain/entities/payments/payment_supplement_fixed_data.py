import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field

from domain.utils.constants import SCHEMA_BILLING

from ..base_entity import ModelBase

aux = Field(default_factory=uuid.uuid4, primary_key=True)

class PaymentSupplementFixedData(ModelBase, table=True):
    __tablename__ = "payment_supplement_fixed_data"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "payment_supplement_fixed_data_id"
    payment_supplement_fixed_data_id: uuid.UUID = aux
    payment_supplement_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment_supplement.payment_supplement_id"
    )
    formatted_folio: str = Field(max_length=250)
    company_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.companies.company_id"
    )
    ri: str = Field(max_length=20)
    company_zip_code: str = Field(max_length=20)
    regimen_fiscal_emisor: str = Field(max_length=250)
    rfc_emisor_cuenta_ordenante: str = Field(max_length=250)
    id_direccion_emision: str = Field(max_length=250)
    pago_fecha_pago: datetime = Field(default=None)
    rfc_receptor: str = Field(max_length=250)
    customer_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customers.customer_id"
    )
    customer_name_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customer_names.customer_name_id"
    )
    customer_address_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customers_address.customer_address_id"
    )
    id_externo_receptor: str = Field(max_length=250)
    receptor_short_name: str = Field(max_length=250)
    receptor_name: str = Field(max_length=250)
    regimen_fiscal_receptor: str = Field(max_length=250)
    domicilio_fiscal_receptor: str = Field(max_length=250)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime] = Field(default=None)
