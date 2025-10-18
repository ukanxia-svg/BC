from typing import List
import uuid
from sqlmodel import Field, Relationship
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class SubsidiaryCompanies(ModelBase, table=True):
    __tablename__ = "subsidiary_companies"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    subsidiary_company_id: uuid.UUID = Field(primary_key=True, default=None)
    subsidiary_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id")
    object_status_id: uuid.UUID = Field(default=None)
    company_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.companies.company_id")
    society: str = Field(default=None)
    emission_address_number: int = Field(default=None)

class SubsidiaryCompanyBusiness(ModelBase, table=True):
    __tablename__ = "subsidiary_company_business"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    subsidiary_company_business_id : uuid.UUID = Field(primary_key=True, default=None)
    subsidiary_company_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiary_companies.subsidiary_company_id")
    business_area_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.business_areas.business_area_id")
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")

class SubsidiaryCompaniesIds(ModelBase, Table = True):
    subsidiary_company_id: uuid.UUID = Field(default=None)
    company_id: uuid.UUID = Field(default=None)

class SubsidiaryCompaniesFilter(ModelBase):
    subsidiary_companies: SubsidiaryCompanies = Field(default=None)
    subsidiary_companies_ids: List[SubsidiaryCompanies] = []


class SubsidiaryCompaniesBusinessIds(ModelBase, Table = True):
    subsidiary_company_business_id: uuid.UUID = Field(default=None)
    business_area_id: uuid.UUID = Field(default=None)
class SubsidiaryCompanyWithBusiness(ModelBase):
    subsidiary_company_business: SubsidiaryCompanyBusiness = Field(default=None)
    subsidiary_company_business_ids: list[SubsidiaryCompaniesBusinessIds] = []


