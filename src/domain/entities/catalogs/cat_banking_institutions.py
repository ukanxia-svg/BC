import uuid
import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from domain.utils.constants import SCHEMA_BILLING

class CatBankingInstitution(SQLModel, table=True):
    __tablename__ = "cat_banking_institutions"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_banking_institutions_id"
    cat_banking_institution_id: uuid.UUID = Field(primary_key=True, default=None)
    short_name: Optional[str] = Field(default=None)
    name: Optional[str] = Field(default=None)
    bank_account: Optional[str] = Field(default=None)
    bank_reference: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime.datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime.datetime] = Field(default=None)
