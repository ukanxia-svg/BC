import math
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation, ROUND_UP

def round_sat(number, decimals=0):
    if isinstance(number, str):
        number = float(number)
    
    factor = 10 ** decimals
    return math.ceil(number * factor) / factor

def to_fixed(number):
    if isinstance(number, str):
        number = float(number)
        
    return math.ceil(number / 5) * 5

def round_up_totals(number):
    if isinstance(number, str):
        number = float(number)
    valor_decimal = Decimal(str(number))
    value_rounded = round_up(valor_decimal,4)
    valor_decimal = Decimal(str(value_rounded))
    return valor_decimal.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)  

def safe_decimal(value, default=0):
    try:
        return Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(default)
    
def round_up(number, decimals=2):
        # Creamos la precisión basada en el número de decimales
    factor = Decimal(f'1.{"0" * decimals}')
    # Redondeamos hacia arriba según el factor
    return float(Decimal(str(number)).quantize(factor, rounding=ROUND_UP))


def redondeo_sat(numero):
    return float(Decimal(str(numero)).quantize(Decimal('0.01'), rounding=ROUND_UP))

def round_up_total_sat(valor):
    
    valor_str = f"{valor:.6f}"  
    entero, decimales = valor_str.split(".")
    
    if len(decimales) < 3:
        return round(valor, 2)
    
    primer_dos = int(decimales[:2]) 
    tercer_decimal = int(decimales[2])
    
    if tercer_decimal >= 5:
        primer_dos += 1  
    
    resultado = float(f"{entero}.{primer_dos:02}")
    return resultado

def to_decimal_with_two_places(value):
    return Decimal(value).quantize(Decimal("0.00"), rounding=ROUND_HALF_UP)

