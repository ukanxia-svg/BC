import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List
from domain.utils.constants import SCHEMA_BILLING

class CustomerNameIntegrationRegimenFiscal(ModelBase, table=True):
    __tablename__ = "customer_names_regimen_integration"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_name_regimen_integration_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_name_integration_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customer_names_integration.customer_name_integration_id")
    cat_regimenfiscal_sat_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_regimenfiscal_sat.cat_regimenfiscal_sat_id")
