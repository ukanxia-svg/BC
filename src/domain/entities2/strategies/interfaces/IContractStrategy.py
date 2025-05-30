from abc import ABC, abstractmethod
from decimal import Decimal

class ContractAmountStrategy(ABC):
    @abstractmethod
    def calculate(self, subtotal: Decimal, IVA: Decimal) -> Decimal:
        """Calcula el total del contrato."""
        pass