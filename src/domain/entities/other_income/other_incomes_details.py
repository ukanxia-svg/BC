from sqlmodel import Field
from typing import Optional
from datetime import date
from decimal import Decimal
from uuid import UUID

from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class OtherIncomeDetail(ModelBase, table=True):
    __tablename__ = "other_income_details"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    
    other_income_detail_id: UUID = Field(primary_key=True)
    other_income_id: UUID = Field(foreign_key=f"{SCHEMA_BILLING}.other_incomes.other_income_id")
    income_date: date = Field()
    income_amount: Decimal = Field()
    program_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.programs.program_id")
    cat_program_section_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_program_sections.cat_program_section_id")
    cat_coverage_type_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_coverage_types.cat_coverage_type_id")
    channel_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.channels.channel_id")
    cat_network_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_networks.cat_network_id")
    cat_transmitter_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_transmitters.cat_transmitter_id")
    cat_country_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_countries.cat_country_id")
    cat_state_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_states.cat_state_id")
    sap_account_id: Optional[UUID] = None
    accounting_date: Optional[date] = None
    profit_amount: Optional[Decimal] = None
    center_cost: Optional[str] = Field(default=None, max_length=20)
    description: Optional[str] = Field(default=None, max_length=200)
    accounting_document: Optional[str] = Field(default=None, max_length=40)
    external_id: Optional[str] = Field(default=None, max_length=25)
    object_status_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")
    