def is_positive_numeric(value: str | int | float) -> bool:
    """
    Verifica si el valor es numérico (entero, flotante o string convertible)
    y si es mayor que cero.
    """
    try:
        number = float(value)
        return number > 0
    except (ValueError, TypeError):
        return False
    
import re

def is_valid_postal_code(value: str) -> bool:
    return bool(re.fullmatch(r"\d{1,5}", value))

def is_valid_process_type(value: str) -> bool:
    return value in {"01", "02"}

def is_numeric_string(value: str) -> bool:
    return bool(re.fullmatch(r"\d+", value))

def is_alpha_string(value: str) -> bool:
    return bool(re.fullmatch(r"[0-9A-Za-zÁÉÍÓÚáéíóúÑñ\s\.,\-\(\)\$%\"\'\/&]+", value))

def has_no_whitespace(value: str) -> bool:
    """
    Verifica que el valor no contenga espacios en blanco.
    Retorna True si NO tiene espacios, False en caso contrario.
    """
    if not isinstance(value, str):
        return False
    return bool(re.fullmatch(r"\S+", value))
