from decimal import Decimal
from enum import Enum
import uuid
import datetime
import pendulum
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship, SQLModel
from typing import TYPE_CHECKING, List, Optional
from domain.entities.customers.customer_name_regimenfiscal import CustomerNameRegimenFiscal
from domain.entities.customers.customer_names import CustomerNames
from domain.utils.constants import SCHEMA_BILLING, TZ
from domain.entities.customers.shared_customers import SharedCustomers
from domain.entities.companies.subsidiary import Subsidiaries

if TYPE_CHECKING:
    from domain.entities.invoice.invoices import Invoices
    from domain.entities.catalogs.cat_invoices_outer_id import CatInvoicesOuterId



class Base(ModelBase):
    class config:
        orm_mode = True

    def as_dict(self):  # Hacer revision tecnica de funcionalidad
        result = {}
        for column in self.__table__.columns:
            name = column.name
            value = getattr(self, name)

            if isinstance(value, Enum):
                result[name] = value.value
            elif isinstance(value, uuid.UUID):
                result[name] = str(value)
            elif isinstance(value, Decimal):
                result[name] = str(value)
            elif isinstance(value, datetime.datetime):
                result[name] = value.isoformat()
            else:
                result[name] = value
        return result

class Customers(ModelBase, table=True):
    __tablename__ = "customers"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_id: uuid.UUID = Field(primary_key=True, default=None)
    short_name: str = Field(default=None)
    name: str = Field(default=None)
    long_name: str = Field(default=None)
    rfc: str = Field(default=None)
    zip_code: str = Field(default=None)
    subsidiary_id: str = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id")
    cat_customer_classification_id: Optional[uuid.UUID] = Field(default=None)
    customer_diamond: int = Field(default=0)
    customer_number: int = Field(default=0)
    
    link_customer_name: List["CustomerNames"] = Relationship(
        back_populates="customer_data_customer_name"
    )
    link_customers: list["Invoices"] = Relationship(
        back_populates="customer"
    )
    link_shared_customers: list["SharedCustomers"] = Relationship(
        back_populates="link_customers"
    )
    link_subsidiary: "Subsidiaries" = Relationship(
        back_populates="link_customers"
    )
    link_customers_outer: "CatInvoicesOuterId" = Relationship(
        back_populates="link_customers"
    )

class BaseEntity(Base):
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    created_by: Optional[str] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)
    created_at: datetime.datetime = Field(default= None)
    updated_at: datetime.datetime = Field(default=None)
class BaseCatalogEntity(BaseEntity):
    name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)

class Contacts(BaseEntity, table=True):
    __tablename__ = "contacts"
    contact_id: uuid.UUID = Field(primary_key=True, default=None)
    first_name: str = Field(default=None)
    last_name: str = Field(default=None)
    contact_email_1: str = Field(default=None)
    contact_email_2: str = Field(default=None)
    contact_phone_1: str = Field(default=None)
    contact_phone_2: str = Field(default=None)
    role: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
class CustomerContacts(BaseEntity, table=True):
    __tablename__ = "customer_contacts"
    customer_contact_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_id: uuid.UUID = Field(default=None)
    contact_id: uuid.UUID = Field(default=None)
    subsidiary_id: uuid.UUID = Field(default=None)
    default: int = Field(default=None)
class CustomerAccounts(ModelBase, table=True):
    __tablename__ = "customer_accounts"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_account_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_id: uuid.UUID = Field(default=None)
    account_group_sap_id: uuid.UUID = Field(default=None)
    account_sap: str = Field(default=None)
    account_sap_final: str = Field(default=None)
    associated_account: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)

class CustomerRegister(Base):
    customer: Customers
    customer_accounts: List[CustomerAccounts]
    shared_customer: Optional[SharedCustomers]
    customer_names: Optional[CustomerNames]
    customer_names_regimen: Optional[List[CustomerNameRegimenFiscal]]
    customer_names_list: Optional[List[CustomerNames]]
    shared_customer_list: Optional[List[SharedCustomers]]
    
class SubsidiaryCustomerCreditDays(ModelBase, table=True):
    __tablename__ = "subsidiary_customer_class_credit_days"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True }
    __primary_key__ = "subsidiary_customer_class_credit_day_id"
    subsidiary_customer_class_credit_day_id: uuid.UUID = Field(default=None, primary_key=True)
    subsidiary_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id"
    )
    cat_customer_classification_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key= f"{SCHEMA_BILLING}.cat_customer_classification.cat_customer_classification_id"    
    )
    credit_days: Optional[int] = Field(default=0)

class SubsidiaryCustomerClassBlockDays(ModelBase, table=True):
    __tablename__ = "subsidiary_customer_class_block_days"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True }
    __primary_key__ = "subsidiary_customer_class_block_day_id"
    subsidiary_customer_class_block_day_id: uuid.UUID = Field(default=None, primary_key=True)
    subsidiary_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id"
    )
    cat_customer_classification_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_customer_classification.cat_customer_classification_id"    
    )
    block_days: Optional[int] = Field(default=0)
    customer_diamond_days: Optional[int] = Field(default=0)
class CustomerClassification(ModelBase, table=True):
    __tablename__ = "cat_customer_classification"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}    
    cat_customer_classification_id: Optional[uuid.UUID] = Field(
        default=None,
        primary_key=True
    )    
    name: str = Field(max_length=255, index=True)
    short_name: str = Field(max_length=100)
    long_name: str = Field(max_length=500)
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id",
        index=True
    )
