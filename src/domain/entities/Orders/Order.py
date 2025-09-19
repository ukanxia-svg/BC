from sqlmodel import Field
from typing import Optional
from datetime import datetime
from uuid import UUID
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class Order(ModelBase, table=True):
    __tablename__ = "orders"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    
    order_id: UUID = Field(primary_key=True)
    customer_id: UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customers.customer_id")
    business_area_id: UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.business_areas.business_area_id")
    subsidiary_id: UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id")
    product_id: UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.products.product_id")
    object_status_id: UUID = Field(foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")
    cat_moneda_sat_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_moneda_sat.cat_moneda_sat_id")
    cat_tax_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_taxes.cat_tax_id")
    contract_integration_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.contracts.contract_id")
    campaign_detail_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.campaign_details.campaign_detail_id")
    folio: Optional[int] = Field(default=None)
    description: Optional[str] = None
    external_id: Optional[str] = Field(default=None, max_length=25)
    begin_date: Optional[datetime] = Field(default=None)
    end_date: Optional[datetime] = Field(default=None)