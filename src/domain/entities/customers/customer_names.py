import uuid

import sqlmodel
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, Optional, List
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.customers.customer_address_preference import CustomerAddressPreference
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.customers.customers import Customers
    from src.domain.entities.customers.customer_address import CustomerAddress
    from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.customers.customer_name_regimenfiscal import CustomerNameRegimenFiscal

class CustomerNames(ModelBase, table=True):
    __tablename__ = "customer_names"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_name_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)
    rfc: str = Field(default=None)
    customer_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customers.customer_id")
    object_status_id: uuid.UUID = Field(default=None)
    subsidiary_id: uuid.UUID = Field(default=None)
    customer_data_customer_name: List["Customers"] = Relationship(back_populates="link_customer_name")
    link_customer_name_regimenfiscal: List["CustomerNameRegimenFiscal"] = Relationship(back_populates="customer_name_data_customer_name_regimenfiscal")
    link_customer_address: List["CustomerAddress"] = Relationship(back_populates="customer_name_data_customer_address")
    link_customer_address_preference: List["CustomerAddressPreference"] = Relationship(
        back_populates="customer_name_data_customer_address_preference"
    )
    link_customer_names: "InvoiceFixData" = Relationship(
        back_populates="customer_names",
        sa_relationship_kwargs={
            "foreign_keys": "[InvoiceFixData.customer_name_id]"
        }
    )

class CustomerNamesModel(ModelBase):
    customerNames: CustomerNames
    customerNameRegimenFiscal: CustomerNameRegimenFiscal
    customer_data_customer_name: List["Customers"] = Relationship(back_populates="link_customer_name")
    link_customer_name_regimenfiscal: List["CustomerNameRegimenFiscal"] = Relationship(back_populates="customer_name_data_customer_name_regimenfiscal")
    link_customer_address: List["CustomerAddress"] = Relationship(back_populates="customer_name_data_customer_address")

    link_customer_address_preference: List["CustomerAddressPreference"] = Relationship(
        back_populates="customer_name_data_customer_address_preference"
    )
