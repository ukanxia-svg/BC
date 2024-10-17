import math

def round_up(number, decimals=0):
    if isinstance(number, str):
        number = float(number)
    
    factor = 10 ** decimals
    
    return math.ceil(number * factor * 2) / (factor * 2)

def to_fixed(number):
    if isinstance(number, str):
        number = float(number)
        
    return math.ceil(number / 5) * 5