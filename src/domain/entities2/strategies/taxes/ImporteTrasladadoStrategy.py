from decimal import Decimal, ROUND_HALF_UP
from domain.entities2.Invoices.InvoiceEntity import Invoices
from domain.entities2.strategies.interfaces.ITotalTrasladadoStrategy import ITotalTrasladado

class ImporteTrasladadoStrategy(ITotalTrasladado):
    """
    Estrategia para calcular el importe trasladado.
    """

    def calculate(self, context: Invoices ) -> Decimal:
        """
         Estrategia que toma:
         base = subtotal + ieps_amount - discount
        """
        
        return Decimal(Decimal(context.subtotal) + Decimal(context.ieps_amount) - Decimal(context.discount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
