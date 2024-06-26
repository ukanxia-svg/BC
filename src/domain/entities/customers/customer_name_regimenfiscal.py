import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.customers.customer_names import CustomerNames
    from src.domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat


class CustomerNameRegimenFiscal(ModelBase, table=True):
    __tablename__ = "customer_name_regimenfiscal"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    customer_name_regimenfiscal_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_name_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customer_names.customer_name_id")
    is_preference: bool = Field(default=False)
    cat_regimenfiscal_sat_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_regimenfiscal_sat.cat_regimenfiscal_sat_id")#regimenfiscal_id
    object_status_id: uuid.UUID = Field(default=None)

    customer_name_data_customer_name_regimenfiscal: List["CustomerNames"] = (
        Relationship(back_populates="link_customer_name_regimenfiscal")
    )

    cat_regimenfiscal_sat: "CatRegimenfiscalSat" = Relationship(back_populates="customer_name_regimenfiscals")
