from decimal import Decimal
from enum import Enum
import uuid
import datetime
import pendulum
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship, SQLModel
from typing import TYPE_CHECKING, List, Optional
from domain.entities.customers.customer_names_integration import CustomerNamesIntegration
from domain.utils.constants import SCHEMA_BILLING, TZ
from domain.entities.customers.shared_customers import SharedCustomers

if TYPE_CHECKING:
    from src.domain.entities.customers.customer_names import CustomerNames
    from domain.entities.invoice.invoices import Invoices
    from domain.entities.companies.subsidiary import Subsidiaries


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

class CustomersIntegration(ModelBase, table=True):
    __tablename__ = "customers_integration"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_integration_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_id: uuid.UUID = Field(default=None)
    customer_principal_id: uuid.UUID = Field(default=None)
    name: str = Field(default=None, max_length=252)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None, max_length=252)
    rfc: str = Field(default=None, max_length=50)
    zip_code: str = Field(default=None, max_length=10)
    object_id: str = Field(default=None)
    status_id: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")
    cat_region_id: uuid.UUID = Field(default=None)
    cat_country_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_countries.cat_country_id")
    cat_state_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_states.cat_state_id")
    subsidiary_id: str = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id")
    customer_email_1: str = Field(default=None)
    customer_email_2: str = Field(default=None)
    customer_phone_1: str = Field(default=None)
    customer_phone_2: str = Field(default=None)
    reference_key: str = Field(default=None)
    customer_parent_id: uuid.UUID = Field(default=None)
    customer_special: int = Field(default=0)
    customer_diamond: int = Field(default=0)
    cat_customer_classification_id: Optional[uuid.UUID] = Field(default=None)
    account_sap_cie: int = Field(default=None)
    fundation_date: str = Field(default=None)
    customer_slogan: str = Field(default=None)
    customer_logo: str = Field(default=None)
    customer_history: str = Field(default=None)
    cofepris_permission_number: str = Field(default=None)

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

    
class CustomerAccountsIntegration(ModelBase, table=True):
    __tablename__ = "customer_accounts_integration"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_account_integration_id: uuid.UUID = Field(primary_key=True, default=None)
    account_group_sap_id: uuid.UUID = Field(default=None)
    customer_integration_id: uuid.UUID = Field(default=None)
    account_sap: int = Field(default=None)
    sap_account: int = Field(default=None)
    associated_account: int = Field(default=None)
    account_sap_final: int = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)

class SharedCustomersIntegration(ModelBase, table=True):
    __tablename__ = "shared_customers_integration"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    shared_customer_integration_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_integration_id: uuid.UUID = Field(default=None)
    subsidiary_id: uuid.UUID = Field(default=None)
    reference_key: str = Field(default=None, max_length=50)
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")

class CustomerIntegrationRegister(Base):
    customer_integration_clone: CustomersIntegration
    customer_accounts: List[CustomerAccountsIntegration]
    shared_customers: List[SharedCustomersIntegration]
    customer_names: List[CustomerNamesIntegration]
    