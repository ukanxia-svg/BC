from typing import Optional

from sqlmodel import Field, SQLModel
from datetime import datetime
import pendulum


def mexico_current_time():
    timezone = "America/Mexico_City"
    return pendulum.now(timezone)


class ModelBase(SQLModel):
    created_by: Optional[str] = Field(default=None, max_length=150)
    created_at: Optional[datetime] = Field(default_factory=mexico_current_time)
    updated_by: Optional[str] = Field(default=None, max_length=150)
    updated_at: Optional[datetime] = Field(default_factory=mexico_current_time)

    def to_dict(self):
        return {
            column.name: getattr(self, column.name) for column in self.__table__.columns
        }
