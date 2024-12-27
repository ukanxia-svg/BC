import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field
from domain.utils.constants import SCHEMA_BILLING

class Products(ModelBase, table=True):
    __tablename__ = "products"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    product_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    cat_product_type_id: uuid.UUID = Field(default=None)
    air_on: int = Field(default=None)
    cat_product_type_id: uuid.UUID = Field(default=None)