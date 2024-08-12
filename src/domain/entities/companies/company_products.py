from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

class CompanyProducts(ModelBase, table=True):
    __tablename__ = "company_products"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    company_product_id: uuid.UUID = Field(primary_key=True, default=None)
    company_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.companies.company_id")
    product_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.products.product_id")
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")