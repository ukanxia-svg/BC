import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.customers.customer_names import CustomerNames


class CustomerNameRegimenFiscal(ModelBase, table=True):
    __tablename__ = "customer_name_regimenfiscal"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_name_regimenfiscal_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_name_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customer_names.customer_name_id"
    )
    # regimenfiscal_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_regimenfiscal_sat.cat_regimenfiscal_sat_id")
    regimenfiscal_id: uuid.UUID = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)

    customer_name_data_customer_name_regimenfiscal: List["CustomerNames"] = (
        Relationship(back_populates="link_customer_name_regimenfiscal")
    )
