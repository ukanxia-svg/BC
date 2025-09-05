from datetime import date
from decimal import Decimal
from sqlmodel import Field
from typing import Optional
from uuid import UUID
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING



class CatOtherIncomesType(ModelBase, table=True):
    __tablename__ = "cat_other_incomes_types"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    
    cat_other_incomes_type_id: UUID = Field(primary_key=True)
    name: Optional[str] = Field(default=None, max_length=100)
    short_name: Optional[str] = Field(default=None, max_length=50)
    long_name: Optional[str] = Field(default=None, max_length=250)
    is_account_forsale: Optional[bool] = None
    is_send_sap: Optional[bool] = None
    is_event: Optional[bool] = None
    is_billable: Optional[bool] = None
    external_id: Optional[str] = Field(default=None, max_length=25)
    object_status_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")
