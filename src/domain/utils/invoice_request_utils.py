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
    return bool(re.fullmatch(r"[A-Za-zÁÉÍÓÚáéíóúÑñ\s]+", value))
