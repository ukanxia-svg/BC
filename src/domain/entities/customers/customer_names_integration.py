import uuid
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class CustomerNamesIntegration(ModelBase, table=True):
    __tablename__ = "customer_names_integration"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_name_integration_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None, max_length=200)
    short_name: str = Field(default=None, max_length=100)
    long_name: str = Field(default=None, max_length=250)
    customer_integration_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customers_integration.customer_integration_id")
    rfc: str = Field(default=None, max_length=50)
    object_status_id: uuid.UUID = Field(default=None)
    subsidiary_id: uuid.UUID = Field(default=None)

class CustomerNamesRegimenIntergation(ModelBase, table=True):
    __tablename__= "customer_names_regimen_integration"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_name_regimen_integration_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_name_integration_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customer_names_integration.customer_name_integration_id")
    cat_regimenfiscal_sat_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_regimenfiscal_sat.cat_regimenfiscal_sat_id")
    is_preference: bool = Field(default=True)