import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field

from domain.utils.constants import SCHEMA_BILLING

from ..base_entity import ModelBase

aux = Field(default_factory=uuid.uuid4, primary_key=True)

class PaymentSupplementDataBanking(ModelBase, table=True):
    __tablename__ = "payment_supplement_data_banking"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "payment_supplement_data_banking_id"
    payment_supplement_data_banking_id: uuid.UUID = aux
    payment_supplement_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.payment_supplement.payment_supplement_id"
    )
    cat_banking_institution_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_banking_institutions.cat_banking_institution_id"
    )
    rfc_emisor_cta_ord: str = Field(max_length=250)
    nom_banco_ord_ext: str = Field(max_length=250)
    cta_ordenante: str = Field(max_length=250)
    rfc_emisor_cta_ben: str = Field(max_length=250)
    cta_beneficiario: str = Field(max_length=250)
    tipo_cad_pago: str = Field(max_length=250)
    cert_pago: str = Field(max_length=250)
    cad_pago: str = Field(max_length=250)
    sello_pago: str = Field(max_length=250)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime] = Field(default=None)