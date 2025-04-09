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
    cat_banking_institution_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_banking_institutions.cat_banking_institution_id"
    )
    pago_rfc_emisor_cta_ord: str = Field(max_length=250)
    pago_nom_banco_ord_ext: str = Field(max_length=250)
    pago_cta_ordenante: str = Field(max_length=250)
    pago_rfc_emisor_cta_ben: str = Field(max_length=250)
    pago_cta_beneficiario: str = Field(max_length=250)
    pago_tipo_cad_pago: str = Field(max_length=250)
    pago_cert_pago: str = Field(max_length=250)
    pago_cad_pago: str = Field(max_length=250)
    pago_sello_pago: str = Field(max_length=250)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime] = Field(default=None)