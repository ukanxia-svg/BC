import datetime
from typing import Optional
import uuid
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class cat_daily_exchange_rate(ModelBase, table=True):
    __tablename__ = "cat_daily_exchange_rate"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    
    cat_daily_exchange_rate_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    cat_moneda_sat_id: Optional[uuid.UUID] = Field(default=None)
    exchange_rate_date: Optional[datetime.date] = Field(default=None)
    exchange_rate_value: Optional[float] = Field(default=None)
    created_by: Optional[str] = Field(default=None)
    created_at: Optional[datetime.datetime] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    updated_at: Optional[datetime.datetime] = Field(default=None)