from sqlmodel import select
from datetime import datetime
from sqlmodel import SQLModel

from domain.entities.filter import FilterBilling

def apply_filters(query: select, model: SQLModel, filters: FilterBilling) -> select:
    if not filters:
        return query  # Si no se proporcionan filtros, devolver la consulta sin modificaciones

    for field_name, field_value in filters.model_dump().items():
        if field_value is not None:
            # Convertir las fechas si es necesario
            if isinstance(field_value, str):
                try:
                    field_value = datetime.strptime(field_value, "%Y-%m-%d")
                except ValueError:
                    pass  # El valor no es una fecha, se deja como está

            # Aplicar el filtro a la consulta
            query = query.where(getattr(model, field_name) == field_value)
    return query