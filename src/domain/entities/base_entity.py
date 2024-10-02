from typing import Optional

from sqlmodel import Field, SQLModel
import pendulum
from datetime import datetime, date
from pendulum.datetime import DateTime
from uuid import UUID
from decimal import Decimal
from enum import Enum
from typing import Optional
from sqlmodel import SQLModel, Field
from logging import getLogger

logger = getLogger(__name__)


def mexico_current_time():
    timezone = "America/Mexico_City"
    return pendulum.now(timezone)


CONVERTIONS_TYPES_DICT = {
    Enum: lambda value: value.value,
    UUID: str,
    datetime: lambda value: value.isoformat(),
    date: lambda value: value.isoformat(),
    Decimal: int,
    str: lambda value: value,
    DateTime: lambda value: value.isoformat(),
    int: lambda value: value,
}


def convert_value(value):

    if value is None:
        return value

    if type(value) in CONVERTIONS_TYPES_DICT:
        return CONVERTIONS_TYPES_DICT[type(value)](value)

    logger.warning(f"Type {type(value)} not found in convertions types dict")
    return value


class ModelBase(SQLModel):
    created_by: Optional[str] = Field(default=None, max_length=150)
    created_at: Optional[datetime] = Field(default_factory=mexico_current_time)
    updated_by: Optional[str] = Field(default=None, max_length=150)
    updated_at: Optional[datetime] = Field(default_factory=mexico_current_time)

    def to_dict(self):
        return {
            column.name: getattr(self, column.name) for column in self.__table__.columns
        }
    
    def as_dict(self):
        result = {}
        for column in self.__table__.columns:
            name = column.name
            value = getattr(self, name)
            result[name] = convert_value(value)

        return result
    
