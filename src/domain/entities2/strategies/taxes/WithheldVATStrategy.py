
from decimal import Decimal, ROUND_HALF_UP
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.strategies.interfaces.ITaxStrategy import ITaxStrategy

class WithheldVATStrategy(ITaxStrategy):
	"""
	Estrategia para calcular el IVA Retenido.
	"""

	def calculate_tax(self, context: InvoiceDetails) -> Decimal:
		"""
		Calcula el IVA RETENIDO a partir del subtotal y la tasa de IVA.

		:param subtotal: El subtotal de la factura.
		:param iva_rate: La tasa de IVA a aplicar (ej. 6.0).
		:return: El monto de IVA RETENIDO calculado.
		"""
		context.iva_amount_withheld = str((Decimal(context.taxable_base) * Decimal(context.iva_amount_withheld)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))