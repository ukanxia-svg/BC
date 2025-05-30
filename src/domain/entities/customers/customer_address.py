import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from domain.entities.invoice.invoice_fix_data import InvoiceFixData
    from domain.entities.customers.customer_names import CustomerNames
    from domain.entities.catalogs.cat_countries import CatCountries
    from domain.entities.catalogs.cat_regions import CatRegions


class CustomerAddress(ModelBase, table=True):
    __tablename__ = "customers_address"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_address_id: uuid.UUID = Field(primary_key=True, default=None)
    cat_customer_address_type_id: uuid.UUID = Field(default=None)
    customer_name_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customer_names.customer_name_id"
    )
    cat_region_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_regions.cat_region_id")
    cat_country_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_countries.cat_country_id")
    cat_state_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_states.cat_state_id")
    cat_city_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_cities.cat_city_id")
    cat_municipality_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_municipalities.cat_municipality_id")
    cat_zip_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_zips.cat_zip_id")
    cat_neighborhood_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_neighborhoods.cat_neighborhood_id")
    locality: str = Field(default=None)
    borough: str = Field(default=None)
    state: str = Field(default=None)
    street: str = Field(default=None)
    outdoor_number: str = Field(default=None)
    indoor_number: str = Field(default=None)
    neighborhood: str = Field(default=None)
    zip_code: str = Field(default=None)
    country: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    subsidiary_id: uuid.UUID = Field(default=None)
    

    customer_name_data_customer_address: List["CustomerNames"] = Relationship(
        back_populates="link_customer_address"
    )
    
    link_customer_address: List["InvoiceFixData"] = Relationship(
        back_populates="customer_address"
    )
    
    link_country: "CatCountries" = Relationship(
        back_populates="link_customer_address",
        sa_relationship_kwargs={"foreign_keys":"[CustomerAddress.cat_country_id]"}
    )

    link_region: "CatRegions" = Relationship(
        back_populates="link_customer_address",
        sa_relationship_kwargs={"foreign_keys":"[CustomerAddress.cat_region_id]"}
    )

