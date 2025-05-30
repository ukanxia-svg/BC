

from decimal import ROUND_HALF_UP, Decimal
from domain.entities2.strategies.interfaces.IWithholdingTaxStrategy import IWithholdingTaxStrategy


# 2) Estrategia “por millar”
class ThousandRetainedTaxStrategy(IWithholdingTaxStrategy):
    def calculate(self, amount_retained: Decimal, subtotal: Decimal) -> Decimal:
        percentage_value = amount_retained / Decimal("1000")
        return (subtotal * percentage_value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

# 3) Estrategia “por porcentaje” o “tasa”
class PercentageRetainedTaxStrategy(IWithholdingTaxStrategy):
    def calculate(self, amount_retained: Decimal, subtotal: Decimal) -> Decimal:
        return ((amount_retained / 100) * subtotal).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

# 4) Estrategia por defecto (sin retención)
class NoRetainedTaxStrategy(IWithholdingTaxStrategy):
    def calculate(self, amount_retained: Decimal, subtotal: Decimal) -> Decimal:
        return 0.0
