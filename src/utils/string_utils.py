from datetime import datetime
from decimal import Decimal, InvalidOperation

def human_join(items, separator=",", last_separator="y"):
    """Join a list of items with separators and natural conjunction."""
    filtered_items = [item for item in items if item]
    
    if len(filtered_items) == 0:
        return ""
    elif len(filtered_items) == 1:
        return filtered_items[0]
    elif len(filtered_items) == 2:
        return f"{filtered_items[0]} {last_separator} {filtered_items[1]}"
    else:
        return f"{separator} ".join(filtered_items[:-1]) + f" {last_separator} {filtered_items[-1]}"


def format_currency(amount, currency_symbol="$", thousands_separator=",", decimal_separator="."):
    """Format a number as currency with thousands separators.
    
    Uses Decimal for precision to avoid floating-point errors in financial calculations.
    """
    try:
        if amount is None:
            amount = 0
        
        # Convert to Decimal to preserve precision
        if isinstance(amount, Decimal):
            amount_decimal = amount
        else:
            amount_decimal = Decimal(str(amount))
        
        formatted = f"{amount_decimal:,.2f}"
        
        # Use a Unicode private use character as temporary placeholder to avoid collisions
        TEMP_PLACEHOLDER = "\uE000"  # Unicode private use area, unlikely in monetary strings
        
        if thousands_separator != ",":
            formatted = formatted.replace(",", TEMP_PLACEHOLDER)
        if decimal_separator != ".":
            formatted = formatted.replace(".", decimal_separator)
        if thousands_separator != ",":
            formatted = formatted.replace(TEMP_PLACEHOLDER, thousands_separator)
        
        return f"{currency_symbol}{formatted}"
        
    except (ValueError, TypeError, InvalidOperation):
        return f"{currency_symbol}0{decimal_separator}00"


def format_datetime(date_value, format_string="%d/%m/%Y %H:%M"):
    """Format date to dd/mm/yyyy HH:MM."""
    if not date_value:
        return ""
    
    try:
        if isinstance(date_value, datetime):
            return date_value.strftime(format_string)
        
        if isinstance(date_value, str):
            input_formats = [
                "%Y-%m-%dT%H:%M:%S.%f%z",
                "%Y-%m-%dT%H:%M:%S%z",
                "%Y-%m-%dT%H:%M:%S.%fZ",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%SZ",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d",
            ]
            
            for input_format in input_formats:
                try:
                    parsed_date = datetime.strptime(date_value, input_format)
                    return parsed_date.strftime(format_string)
                except ValueError:
                    continue
        
        return ""
        
    except (ValueError, TypeError, AttributeError):
        return ""
