from decimal import Decimal
from domain.entities2.strategies.interfaces.IWithholdingTaxStrategy import IWithholdingTaxStrategy
from domain.entities2.strategies.taxes.WithholdingTaxStrategy import NoRetainedTaxStrategy, PercentageRetainedTaxStrategy, ThousandRetainedTaxStrategy


class RetainedTaxCalculator:
    _strategies: dict[str, IWithholdingTaxStrategy] = {
        "MILLAR": ThousandRetainedTaxStrategy(),
        "PORCENTAJE": PercentageRetainedTaxStrategy(),
        "TASA": PercentageRetainedTaxStrategy(),
    }

    @classmethod
    def calculate(cls, amount_retained: Decimal, type_retained: str, subtotal: Decimal) -> Decimal:
        strategy = cls._strategies.get(type_retained.upper(), NoRetainedTaxStrategy())
        return strategy.calculate(Decimal(amount_retained), Decimal(subtotal))