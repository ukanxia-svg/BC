from sqlmodel import Field
from typing import Optional
from uuid import UUID
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class Order(ModelBase, table=True):
    __tablename__ = "orders"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    
    order_id: UUID = Field(primary_key=True)
    order_code: int = Field()
    order_description: Optional[str] = None
    subsidiary_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id")
    customer_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customers.customer_id")
    business_area_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.business_areas.business_area_id")
    external_id: Optional[str] = Field(default=None, max_length=25)
    object_status_id: UUID = Field(foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")