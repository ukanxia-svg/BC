import math
from decimal import Decimal, ROUND_HALF_UP


def round_up(number, decimals=0):
    if isinstance(number, str):
        number = float(number)
    
    factor = 10 ** decimals
    
    return math.ceil(number * factor * 2) / (factor * 2)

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