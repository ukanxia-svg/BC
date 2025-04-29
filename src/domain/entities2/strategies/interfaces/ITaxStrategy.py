from abc import ABC, abstractmethod
from decimal import Decimal

from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails

class ITaxStrategy(ABC):
	"""
	Define los métodos que toda estrategia de cálculo de impuestos debe implementar.
	"""

	@abstractmethod
	def calculate_tax(self, context: InvoiceDetails) -> Decimal:
		"""
		Calcula el impuesto basado en la cantidad dada.
		
		:param amount: Monto sobre el cual se calculará el impuesto.
		:param tax_rate: Tasa de impuesto a aplicar.
		:return: Monto del impuesto calculado.
		"""
		pass
