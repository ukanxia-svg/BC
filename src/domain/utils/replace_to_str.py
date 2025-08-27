from datetime import datetime, date, time
import uuid
from decimal import Decimal
from collections.abc import Mapping, Iterable
from result import Err
from domain.utils.constants import REGIMENES_PERSONA_FISICA, REGIMENES_PERSONA_MORAL


def replace_to_str(data):
    """Recursively convert certain types to strings in a data structure."""
    if isinstance(data, (uuid.UUID, datetime, date, time, Decimal, bool)):
        return str(data)
    elif isinstance(data, Mapping):
        return {key: replace_to_str(value) for key, value in data.items()}
    elif isinstance(data, Iterable) and not isinstance(data, (str, bytes)):
        return type(data)(replace_to_str(item) for item in data)
    else:
        return replace_none(data)
    
def replace_to_str_json(data):
    """Recursively convert certain types to strings in a data structure."""
    if isinstance(data, (uuid.UUID, datetime, date, time, Decimal)):
        return str(data)
    elif isinstance(data, bool):
        return data  # ✅ mantener bool
    elif isinstance(data, Mapping):
        return {key: replace_to_str_json(value) for key, value in data.items()}
    elif isinstance(data, Iterable) and not isinstance(data, (str, bytes)):
        return type(data)(replace_to_str_json(item) for item in data)
    else:
        return replace_none(data)

def replace_none(data, replace=""):
    """Replace None or empty string values with a specified value."""
    return replace if data is None or data == "" else data

#Funcion para convertir valores en UUID
def to_uuid(value):
    if value and not isinstance(value, uuid.UUID):
        try:
            return uuid.UUID(str(value))
        except ValueError:
            pass
    return value 

#Funcion para convertitr UUID en String
def convert_uuids_to_str(obj):
    if isinstance(obj, dict):
        return {k: convert_uuids_to_str(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_uuids_to_str(i) for i in obj]
    elif isinstance(obj, uuid.UUID):
        return str(obj)
    else:
        return obj

def transform_result(results):
    result_list = [
        replace_to_str({column: getattr(result, column) for column in result._fields})
        for result in results
    ]
    return next(iter(result_list), None)

def is_empty(value):
    return value in ("", None)

def check_required_fields(data_dict, required_fields):
    for field in required_fields:
        if is_empty(data_dict.get(field)):
            return Err(f"El campo '{field}' está vacío y es requerido")
    return True

def validar_rfc_y_regimen(rfc: str, regimen: str):
    """
    Determina si el RFC es de Persona Física o Moral y valida que el régimen fiscal corresponda.

    Args:
        rfc (str): RFC del cliente.
        regimen (str): Código de régimen fiscal.

    Returns:
        str: Tipo de persona detectado ("M" o "F").
    """
    if not rfc or len(rfc) not in (12, 13):
        return Err("RFC inválido: debe tener 12 o 13 caracteres.")

    # Determinar tipo de persona
    if len(rfc) == 12:
        tipo_persona = "M"  # Persona Moral
    elif len(rfc) == 13:
        tipo_persona = "F"  # Persona Física

    # Validar régimen fiscal según tipo de persona
    if tipo_persona == "M":
        if regimen not in REGIMENES_PERSONA_MORAL:
            return Err(f"Régimen fiscal {regimen} no válido para Persona Moral")
    elif tipo_persona == "F":
        if regimen not in REGIMENES_PERSONA_FISICA:
            return Err(f"Régimen fiscal {regimen} no válido para Persona Física")
    return True
