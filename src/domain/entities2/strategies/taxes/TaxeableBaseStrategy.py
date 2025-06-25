from decimal import Decimal
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.strategies.interfaces.ITaxeableBaseStrategy import ITaxeableBaseStrategy

class TaxableBaseStrategy(ITaxeableBaseStrategy):
    """
    Estrategia para calcular la base gravable de impuestos (subtotal - descuento).
    """

    def calculate_tax(self, context: InvoiceDetails) -> Decimal:
        net_subtotal = Decimal(context.subtotal) - Decimal(context.discount or 0)
        context.taxable_base = net_subtotal.quantize(Decimal("0.01"))
