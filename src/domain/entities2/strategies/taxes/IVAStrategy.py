
from decimal import Decimal
from domain.entities2.strategies.taxes import ITaxStrategy


class IVAStrategy(ITaxStrategy):
	"""
	Estrategia para calcular el IVA.
	"""

	def calculate_tax(self, amount: Decimal, tax_rate: Decimal) -> Decimal:
		"""
		Calcula el IVA basado en la cantidad dada.

		:param amount: Monto sobre el cual se calculará el IVA.
		:param tax_rate: Tasa de IVA a aplicar.
		:return: Monto del IVA calculado.
		"""
		return amount * (tax_rate / 100)
