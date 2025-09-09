from sqlmodel import SQLModel, Field
from typing import Optional
from datetime import datetime, date
from decimal import Decimal
from uuid import UUID
import enum

from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class StatusSapType(str, enum.Enum):
    NUEVO_POR_PROCESAR = "NUEVO POR PROCESAR"
    ERROR_EN_PROCESAR = "ERROR EN PROCESAR"
    REGISTRADO = "REGISTRADO"

class OtherIncomeDetail(ModelBase, table=True):
    __tablename__ = "other_incomes_details"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    
    other_income_detail_id: UUID = Field(primary_key=True)
    order_detail_id: UUID = Field(foreign_key=f"{SCHEMA_BILLING}.order_details.order_detail_id")
    other_income_detail_date: Optional[date] = None
    program_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.programs.program_id")
    cat_program_section_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_program_sections.cat_program_section_id")
    cat_coverage_type_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_coverage_types.cat_coverage_type_id")
    other_income_detail_amount: Optional[Decimal] = None
    channel_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.channels.channel_id")
    channel_group_id: Optional[UUID] = Field(default=None, foreign_key="channel_groups.channel_group_id")
    cat_network_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_networks.cat_network_id")
    cat_transmitter_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_transmitters.cat_transmitter_id")
    cat_country_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_countries.cat_country_id")
    cat_state_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_states.cat_state_id")
    center_cost: Optional[Decimal] = None
    sap_account_id: Optional[UUID] = None
    is_invoiced: Optional[bool] = None
    status_sap: Optional[StatusSapType] = None
    description_detail: Optional[str] = None
    accounting_date: Optional[date] = None
    profit_amount: Optional[Decimal] = None
    accounting_document_number: Optional[str] = Field(default=None, max_length=25)
    detail_lock_sale: Optional[bool] = None
    external_id: Optional[str] = Field(default=None, max_length=25)
    object_status_id: Optional[UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")