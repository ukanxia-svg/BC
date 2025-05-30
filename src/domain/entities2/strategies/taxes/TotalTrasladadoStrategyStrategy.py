
from decimal import ROUND_HALF_UP, Decimal
from domain.entities2.Invoices.InvoiceEntity import Invoices
from domain.entities2.strategies.interfaces.ITotalTrasladadoStrategy import ITotalTrasladado
from domain.utils.constants import RetainedType


class TotalTrasladadoStrategy(ITotalTrasladado):
	"""
	Estrategia para calcular el monto retenido.
	"""

	def calculate(self, context: Invoices) -> float:
		"""
		Calcula el monto monto total trasladado

		:param context: El contexto de la factura.
		"""
		return Decimal(context.iva_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) + Decimal(context.ieps_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

	