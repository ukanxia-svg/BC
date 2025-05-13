from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
import uuid
import pendulum

from domain.entities2.base_class.base_class import BaseClass
from domain.utils.constants import TZ
from domain.utils.status_enums import Generico

@dataclass
class FlightPlan(BaseClass):
    flight_plan_id: Optional[uuid.UUID] = field(default_factory=uuid.uuid4)
    invoice_id: Optional[uuid.UUID] = None
    invoice_detail_id: Optional[uuid.UUID] = None
    cat_sansa_passenger_id: Optional[uuid.UUID] = None
    flight_date: Optional[datetime] = None
    arrival_hour: Optional[str] = None
    checkin_hour: Optional[str] = None
    await_time: Optional[str] = None
    baggage_pieces: Optional[str] = None
    baggage_kg: Optional[str] = None
    overnight: Optional[str] = None
    cat_sansa_airplane_id: Optional[uuid.UUID] = None
    cat_sansa_tripulation_id: Optional[uuid.UUID] = None
    cat_sansa_rate_id: Optional[uuid.UUID] = None
    cat_sansa_destiny_id: Optional[uuid.UUID] = None
    cat_sansa_origin_id: Optional[uuid.UUID] = None
    object_status_id: Optional[uuid.UUID] = field(default_factory=Generico.ACTIVO.value)
    
    def __post_init__(self):
        if isinstance(self.flight_date, str):
            try:
                self.flight_date = pendulum.from_format(self.flight_date, "DD-MM-YYYY", tz=TZ).start_of("day")
            except Exception as e:
                raise ValueError(f"Invalid flight_date format: {e}")