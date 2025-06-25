from typing import TYPE_CHECKING
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanies
from domain.entities.invoice.invoices import Invoices
from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid
from typing import List

if TYPE_CHECKING:
    from domain.entities.customers.customers import Customers
    from domain.entities.customers.shared_customers import SharedCustomers

class Subsidiaries(ModelBase, table=True):
    __tablename__ = "subsidiaries"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    subsidiary_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    subsidiary_type_id: uuid.UUID = Field(default=None)
    zip_code: str = Field(default=None)
    const_centre: str = Field(default=None)
    cat_country_id: uuid.UUID = Field(default=None)
    cat_state_id: uuid.UUID = Field(default=None)
    subsidiary_number: str = Field(default=None)

    link_shared_customers: list["SharedCustomers"] = Relationship(back_populates="link_subsidiary")
    link_customers: list["Customers"] = Relationship(back_populates="link_subsidiary")
    link_subsidiary: list["Invoices"] = Relationship(back_populates="subsidiary")

class SubsidiaryAdress(ModelBase, table=True):
    __tablename__ = "subsidiary_address"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "subsidiary_address_id"
    subsidiary_address_id: uuid.UUID = Field(default=None, primary_key=True)
    subsidiary_id: uuid.UUID = Field(default=None)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")

class SubsidiaryWithCompanies(ModelBase):
    subsidiary_companies: List[SubsidiaryCompanies] = []

