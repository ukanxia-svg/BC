
from decimal import Decimal
from domain.entities2.strategies.taxes import ITaxStrategy

class WithheldVATStrategy(ITaxStrategy):
	"""
	Define los pasos que todo builder de facturas debe implementar.
	"""

	def calculate_tax(self, amount: Decimal, iva_rate: Decimal) -> Decimal:
		"""
		Calcula el IVA RETENIDO a partir del subtotal y la tasa de IVA.

		:param subtotal: El subtotal de la factura.
		:param iva_rate: La tasa de IVA a aplicar.
		:return: El monto de IVA RETENIDO calculado.
		"""
		return amount * (iva_rate / 100)