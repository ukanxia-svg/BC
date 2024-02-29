from typing import Optional
from ..base_entity import ModelBase
from sqlmodel import Field
import uuid


class CatBankingInstitutions(ModelBase, table=True):
    __tablename__ = "cat_banking_institutions"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    __primary_key_name__ = "cat_banking_institution_id"
    cat_banking_institution_id: uuid.UUID = Field(
        default_factory=uuid.uuid4, primary_key=True
    )
    name: str = Field(max_length=232)
    short_name: Optional[str] = Field(default=None, max_length=25)
    bank_account: Optional[str] = Field(default=None, max_length=25)
    bank_reference: Optional[str] = Field(default=None, max_length=25)
