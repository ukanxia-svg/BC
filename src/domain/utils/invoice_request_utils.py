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
