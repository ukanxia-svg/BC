from typing import Optional, Union
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel
from sqlmodel import Field, SQLModel, JSON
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


class ModelSerialize(SQLModel):
    def _serialize_model_instance(cls, instance: BaseModel) -> BaseModel:
        output_fields = cls.model_fields.keys()
        serialized_instance = cls(**{field_name: getattr(instance, field_name) for field_name in output_fields})
        return jsonable_encoder(serialized_instance)

    @classmethod
    def serialize_model_instances(cls, instances: Union[BaseModel, list[BaseModel]]) -> Union[BaseModel, list[BaseModel]]:
        if not isinstance(instances, list):
            # Si solo hay un modelo, llamamos a la función para un solo modelo
            return cls._serialize_model_instance(cls, instances)
        else:
            # Si hay una lista de modelos, los serializamos uno por uno
            return [cls._serialize_model_instance(cls, instance) for instance in instances]