
from decimal import Decimal
from domain.entities2.strategies.taxes import ITaxStrategy

class IEPSStrategy(ITaxStrategy):
	"""
	Define los pasos que todo builder de facturas debe implementar.
	"""

	def calculate_tax(self, amount: Decimal, ieps_rate: Decimal) -> Decimal:
		"""
		Calcula el IEPS a partir del subtotal y la tasa de IEPS.

		:param subtotal: El subtotal de la factura.
		:param ieps_rate: La tasa de IEPS a aplicar.
		:return: El monto de IEPS calculado.
		"""
		return amount * (ieps_rate / 100)