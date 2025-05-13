
from decimal import Decimal
from domain.entities2.Invoices.ContractInvoiceEntity import ContractInvoice
from domain.entities2.strategies.interfaces.IContractStrategy import ContractAmountStrategy


class ContractAmountCalculationStrategy(ContractAmountStrategy):
	"""
	Estrategia para calcular el monto del contrato (monto total).
	"""

	def calculate(self, context:ContractInvoice) -> Decimal:
		iva_amount = Decimal(context.subtotal_amount).quantize(Decimal("0.01")) * Decimal(context.percentage)
		context.total_amount = (Decimal(context.subtotal_amount).quantize(Decimal("0.01")) + iva_amount).quantize(Decimal("0.01"))
	