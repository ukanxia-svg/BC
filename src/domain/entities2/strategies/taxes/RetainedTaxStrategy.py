

from application.services.orchestrators.taxes.RetainedTaxCalculator import RetainedTaxCalculator
from domain.entities2.Invoices.InvoiceEntity import Invoices
from domain.entities2.strategies.interfaces.ITaxStrategy import ITaxStrategy


class RetainedTaxStrategy(ITaxStrategy):
    def calculate_tax(self, context: Invoices) -> None:
        amt   = context.amount_retained      # p. ej. 15
        type = context.type_retained        # p. ej. "MILLAR" o "PORCENTAJE"
        base  = context.subtotal             # subtotal de la factura

        context.amount_retained = str(RetainedTaxCalculator.calculate(amt, type, base))
