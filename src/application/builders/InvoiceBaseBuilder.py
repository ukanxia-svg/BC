from abc import ABC, abstractmethod
from domain.aggregates.InvoiceAggregate import InvoiceAggregate

class IBaseInvoiceBuilder(ABC):
    """
    Define los pasos que todo builder de facturas debe implementar.
    """

    @abstractmethod
    def with_fixed_data(self):
        """Carga e interpreta la sección invoice_fixed_data del JSON."""
        pass

    @abstractmethod
    def with_details(self):
        """Agrega los conceptos o detalles de la factura."""
        pass

    @abstractmethod
    def with_calculated_totals(self):
        """Calcula totales como subtotal, IVA, IEPS, descuento, total, etc."""
        pass
    
    @abstractmethod
    def with_classification(self):
        """Agrega la clasificación de la factura."""
        pass
    
    @abstractmethod
    def build(self) -> InvoiceAggregate:
        """Devuelve el objeto `InvoiceAggregate` completamente construido."""
        pass
