from rapidfuzz import fuzz
import re

def limpiar_codigo(texto):
    """Limpia espacios, guiones y convierte a mayúsculas."""
    return re.sub(r'[^A-Za-z0-9]', '', texto or '').upper()

def codigos_similares(c1, c2, umbral=90):
    """Compara dos códigos con limpieza y fuzzy matching."""
    c1_clean = limpiar_codigo(c1)
    c2_clean = limpiar_codigo(c2)
    return fuzz.ratio(c1_clean, c2_clean) >= umbral
