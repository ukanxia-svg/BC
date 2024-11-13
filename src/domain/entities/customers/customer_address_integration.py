from typing import Optional
import uuid

from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class CustomerAddressIntegration(ModelBase, table=True):
    __tablename__ = "customer_address_integration"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_address_integration_id: uuid.UUID = Field(primary_key=True, default=None)
    cat_customer_address_type_id: Optional[uuid.UUID] = Field(default=None)
    customer_name_integration_id: Optional[uuid.UUID] = Field(default=None)
    cat_region_id: Optional[uuid.UUID] = Field(default=None)
    cat_country_id: Optional[uuid.UUID] = Field(default=None)
    cat_state_id: Optional[uuid.UUID] = Field(default=None)
    cat_city_id: Optional[uuid.UUID] = Field(default=None)
    cat_municipality_id: Optional[uuid.UUID] = Field(default=None)
    cat_zip_id: Optional[uuid.UUID] = Field(default=None)
    cat_neighborhood_id: Optional[uuid.UUID] = Field(default=None)
    locality: Optional[str] = Field(default=None)
    borough: Optional[str] = Field(default=None)
    state: Optional[str] = Field(default=None)
    street: Optional[str] = Field(default=None)
    outdoor_number: Optional[str] = Field(default=None)
    indoor_number: Optional[str] = Field(default=None)
    neighborhood: Optional[str] = Field(default=None)
    zip_code: Optional[str] = Field(default=None)
    country: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)

    name: Optional[str] = Field(default=None, max_length=100)
    short_name: Optional[str] = Field(default=None, max_length=50)
    long_name: Optional[str] = Field(default=None, max_length=250)
    phone_1: Optional[str] = Field(default=None, max_length=50)
    phone_2: Optional[str] = Field(default=None, max_length=50)
    email_1: Optional[str] = Field(default=None, max_length=50)
    email_2: Optional[str] = Field(default=None, max_length=50)
    numinside: Optional[str] = Field(default=None, max_length=25)
    numoutside: Optional[str] = Field(default=None, max_length=25)