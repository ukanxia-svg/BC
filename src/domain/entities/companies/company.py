import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, Optional, List
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from domain.entities.invoice.invoices import Invoices
class Company(ModelBase, table=True):
    __tablename__ = "companies"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    company_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)
    society: str = Field(default=None)
    zip_code: str = Field(default=None)
    issuing_company_id: str = Field(default=None)
    ri: str = Field(default=None)
    cat_regimenfiscal_sat_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_regimenfiscal_sat.cat_regimenfiscal_sat_id")
    object_status_id: uuid.UUID = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)

    linkCompany: list["Invoices"] = Relationship(back_populates="company")