import uuid

from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class CustomerAddressIntegration(ModelBase, table=True):
    __tablename__ = "customer_address_integration"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_address_integration_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None, max_length=100)
    short_name: str = Field(default=None, max_length=50)
    long_name: str = Field(default=None, max_length=250)
    cat_customer_address_type_id: uuid.UUID = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    customer_name_integration_id: uuid.UUID = Field(default=None)
    cat_region_id: uuid.UUID = Field(default=None)
    cat_country_id: uuid.UUID = Field(default=None)
    cat_state_id: uuid.UUID = Field(default=None)
    cat_city_id: uuid.UUID = Field(default=None)
    cat_municipality_id: uuid.UUID = Field(default=None)
    cat_zip_id: uuid.UUID = Field(default=None)
    cat_neighborhood_id: uuid.UUID = Field(default=None)
    subsidiary_id: uuid.UUID = Field(default=None)
    numinside: str = Field(default=None, max_length=25)
    numoutside: str = Field(default=None, max_length=25)
    street: str = Field(default=None, max_length=100)
    phone_1: str = Field(default=None, max_length=50)
    phone_2: str = Field(default=None, max_length=50)
    email_1: str = Field(default=None, max_length=50)
    email_2: str = Field(default=None, max_length=50)
    