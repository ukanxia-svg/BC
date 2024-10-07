from typing import List
import uuid
from sqlmodel import Field, Relationship
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class CatBusinessAreasTypes(ModelBase, table=True):
    __tablename__ = "cat_business_areas_types"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_business_area_type_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    description: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")

class BusinessAreas(ModelBase, table=True):
    __tablename__ = "business_areas"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    business_area_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    description: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")
    cat_business_area_type_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_business_areas_types.cat_business_area_type_id")

class BusinessAreasProducts(ModelBase, table=True):
    __tablename__ = "business_areas_products"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    business_area_product_id: uuid.UUID = Field(primary_key=True, default=None)
    business_area_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.business_areas.business_area_id")
    product_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.products.product_id")
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")

class BusinessAreasProductsId(ModelBase, Table = True):
    business_area_product_id: uuid.UUID = Field(default=None)
    product_id: uuid.UUID = Field(default=None)

class BusinessAreaProductsFilter(ModelBase):
    BusinessAreas_products: BusinessAreasProducts
    BusinessAreas_products_ids: list[BusinessAreasProductsId]

class CatBusinessLine(ModelBase, table=True):
    __tablename__ = "cat_business_line"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_business_line_id"
    cat_business_line_id: uuid.UUID = Field(default=None, primary_key=True)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")



