import uuid
from domain.entities.base_entity import ModelBase
from sqlmodel import Field

class FlightPlan(ModelBase, table=True):
    __tablename__ = "flight_plan"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    flight_plan_id : uuid.UUID = Field(primary_key=True, default=None)
    invoice_id : uuid.UUID = Field(default=None, foreign_key="billing-collect.invoices.invoice_id")
    invoice_detail_id : uuid.UUID = Field(default=None, foreign_key="billing-collect.invoice_details.invoice_detail_id")
    cat_sansa_passenger_id : uuid.UUID = Field(default=None ,foreign_key="billing-collect.cat_sansa_passengers.cat_sansa_passenger_id")
    flight_date : str = Field(default=None)
    arrival_hour: str = Field(default=None)
    checkin_hour : str = Field(default=None)
    await_time : str = Field(default=None)
    baggage_pieces : str = Field(default=None)
    baggage_kg : str = Field(default=None)
    overnight : str = Field(default=None)
    cat_sansa_airplane_id : uuid.UUID = Field(default=None, foreign_key="billing-collect.cat_sansa_airplanes.cat_sansa_airplane_id")
    cat_sansa_tripulation_id : uuid.UUID = Field(default=None, foreign_key="billing-collect.cat_sansa_tripulations.cat_sansa_tripulation_id")
    cat_sansa_destiny_id : uuid.UUID = Field(default=None, foreign_key="billing-collect.cat_sansa_destinities.cat_sansa_destiny_id")
    cat_sansa_origin_id : uuid.UUID = Field(default=None, foreign_key="billing-collect.cat_sansa_destinities.cat_sansa_destiny_id")
    object_status_id : uuid.UUID = Field(default=None)
  