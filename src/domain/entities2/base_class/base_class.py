from dataclasses import dataclass, field
from datetime import datetime
import inspect
from typing import Optional

from domain.entities.base_entity import mexico_current_time

@dataclass
class BaseClass:
    created_by: Optional[str] = field(default=None)
    created_at: Optional[datetime] = field(default_factory=mexico_current_time)
    updated_by: Optional[str] = field(default=None)
    updated_at: Optional[datetime] = field(default_factory=mexico_current_time)
    
    @classmethod
    def from_dict(cls, data: dict):
        """
			Crea una instancia de la clase a partir de un diccionario, filtrando automáticamente
			solo las claves que coinciden con los parámetros definidos en el constructor (__init__).

			Esto evita errores por argumentos no esperados ('unexpected keyword arguments') al usar
			**kwargs con diccionarios que contienen campos adicionales.

			Utiliza 'inspect' para obtener los nombres de los parámetros aceptados por la clase
			y construye una instancia limpia y segura con solo los datos válidos.
		"""
        allowed = inspect.signature(cls).parameters
        filtered = {k: v for k, v in data.items() if k in allowed}
        return cls(**filtered)
