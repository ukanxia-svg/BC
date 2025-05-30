from abc import ABC, abstractmethod
from decimal import Decimal


class IWithholdingTaxStrategy(ABC):
    @abstractmethod
    def calculate(amount_retained: Decimal, subtotal: Decimal ) -> Decimal:
        """Interfaz para Impuesto Retenido."""
        pass