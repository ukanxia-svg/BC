import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field
from domain.utils.constants import SCHEMA_BILLING

class CompanyProductSubsidiary(ModelBase, table=True):
    __tablename__ = "company_product_subsidiary"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    company_product_subsidiary_id: uuid.UUID = Field(primary_key=True, default=None)
    company_product_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.company_products.company_product_id")
    subsidiary_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id")
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)
    society: str = Field(default=None)
