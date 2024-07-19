from typing import Optional
from sqlmodel import Field

from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid

class CatStates(ModelBase, table=True):
    __tablename__ = "cat_states"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_state_id"
    cat_state_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    cat_country_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_countries.cat_country_id")
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    cod_initial: int = Field(default=None)
    cod_final: int = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")