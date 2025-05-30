from abc import ABC, abstractmethod
from typing import Dict, Type

from domain.entities2.Invoices.InvoiceEntity import Invoices


class ITotalTrasladado(ABC):
    @abstractmethod
    def calculate(self, context: Invoices) -> float:
        """Devuelve el importe retenido según la estrategia."""
        ...