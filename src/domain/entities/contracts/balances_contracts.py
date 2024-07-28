import datetime
from decimal import Decimal
from typing import Optional
import uuid
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class balances_contracts(ModelBase, table=True):
    __tablename__="balances_contracts"
    __table_args__ = {"schema":SCHEMA_BILLING, "extend_existing":True}
    __primary_key_name__ ="balance_contract_id"
    balance_contract_id: uuid.UUID = Field(primary_key=True, default=None)
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id") 
    contract_id: uuid.UUID =  Field(default=None, foreign_key=f"{SCHEMA_BILLING}.contracts.contract_id")
    contract_amount: Optional[int] = Field(default=None)
    invoiced_amount: Optional[int] = Field(default=None)
    payment_amount:  Optional[int] = Field(default=None)
    settled_amount:  Optional[int] = Field(default=None)
    final_balance_estimated: Optional[int] = Field(default=None)
    overbill_authorization: Optional[bool] = Field(default=None)
    overbill_amount: Optional[int] = Field(default=None)
 

 