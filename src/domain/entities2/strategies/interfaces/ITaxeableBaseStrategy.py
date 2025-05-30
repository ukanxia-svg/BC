
from abc import abstractmethod
from decimal import Decimal
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails


class ITaxeableBaseStrategy:
	"""
	Interface for Taxeable Base Strategy.
	""" 

	@abstractmethod
	def calculate_taxeable_base(self, context: InvoiceDetails) -> Decimal:
		"""
		Calcula la base gravable para el impuesto.
		
		:param context: Contexto de la factura que contiene los detalles necesarios.
		:return: Monto de la base gravable calculada.
		"""
		pass