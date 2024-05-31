from typing import TYPE_CHECKING, Optional, List
from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid


class CatInvestmentContractType(ModelBase, table=True):
    __tablename__ = "cat_investment_contract_types"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_investment_contract_type_id: Optional[uuid.UUID] = Field(
        primary_key=True, default=None
    )
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
