import uuid
import datetime
from typing import Optional
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class CatBankingInstitution(ModelBase, table=True):
    __tablename__ = "cat_banking_institutions"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_banking_institution_id"
    cat_banking_institution_id: uuid.UUID = Field(primary_key=True, default=None)
    short_name: Optional[str] = Field(default=None)
    name: Optional[str] = Field(default=None)
    bank_account: Optional[str] = Field(default=None)
    bank_reference: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    rfc: Optional[str] = Field(default=None)
    sap_bank: Optional[str] = Field(default=None)
    external_id: Optional[str] = Field(default=None)
