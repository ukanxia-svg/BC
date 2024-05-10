import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field
from domain.utils.constants import SCHEMA_BILLING

class CustomersTypes(ModelBase, table=True):
    __tablename__ = "customer_types"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_customer_type_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None, max_length=50)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None, max_length=100)
    object_status_id: uuid.UUID = Field(default=None)