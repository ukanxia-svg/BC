from datetime import datetime
import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field, Relationship
from typing import TYPE_CHECKING, List
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoices import Invoices
    from src.domain.entities.invoice.invoice_details import InvoiceDetails


class FlightPlan(ModelBase, table=True):
    __tablename__ = "flight_plan"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    flight_plan_id: uuid.UUID = Field(primary_key=True, default=None)
    invoice_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id"
    )
    invoice_detail_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.invoice_details.invoice_detail_id"
    )
    cat_sansa_passenger_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_sansa_passengers.cat_sansa_passenger_id",
    )
    flight_date: datetime = Field(default=None)
    arrival_hour: str = Field(default=None)
    checkin_hour: str = Field(default=None)
    await_time: str = Field(default=None)
    baggage_pieces: str = Field(default=None)
    baggage_kg: str = Field(default=None)
    overnight: str = Field(default=None)
    cat_sansa_airplane_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_sansa_airplanes.cat_sansa_airplane_id",
    )
    cat_sansa_tripulation_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_sansa_tripulations.cat_sansa_tripulation_id",
    )
    cat_sansa_rate_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_sansa_rates.cat_sansa_rate_id",
    )
    cat_sansa_destiny_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_sansa_destinities.cat_sansa_destiny_id",
    )
    cat_sansa_origin_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_sansa_destinities.cat_sansa_destiny_id",
    )
    object_status_id: uuid.UUID = Field(default=None)

    invoice_data_flight_plan: List["Invoices"] = Relationship(
        back_populates="link_invoices_flight_plan"
    )
    invoice_detail_data_flight_plan: List["InvoiceDetails"] = Relationship(
        back_populates="link_invoice_detai_flight_plan"
    )
