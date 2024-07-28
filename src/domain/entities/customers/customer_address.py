import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.customers.customer_names import CustomerNames


class CustomerAddress(ModelBase, table=True):
    __tablename__ = "customers_address"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_address_id: uuid.UUID = Field(primary_key=True, default=None)
    cat_customer_address_type_id: uuid.UUID = Field(default=None)
    customer_name_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customer_names.customer_name_id"
    )
    cat_region_id: uuid.UUID = Field(default=None)
    cat_country_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_countries.cat_country_id")
    cat_state_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_states.cat_state_id")
    cat_city_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_cities.cat_city_id")
    cat_municipality_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_municipalities.cat_municipality_id")
    cat_zip_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_zips.cat_zip_id")
    cat_neighborhood_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_neighborhoods.cat_neighborhood_id")
    locality: str = Field(default=None, max_length=200)
    borough: str = Field(default=None, max_length=200)
    state: str = Field(default=None, max_length=200)
    street: str = Field(default=None, max_length=252)
    outdoor_number: str = Field(default=None, max_length=10)
    indoor_number: str = Field(default=None, max_length=10)
    neighborhood: str = Field(default=None, max_length=252)
    zip_code: str = Field(default=None, max_length=20)
    country: str = Field(default=None, max_length=30)
    object_status_id: uuid.UUID = Field(default=None)

    customer_name_data_customer_address: List["CustomerNames"] = Relationship(
        back_populates="link_customer_address"
    )
