from decimal import Decimal
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.strategies.interfaces.ITaxeableBaseStrategy import ITaxeableBaseStrategy

class TaxableBaseStrategy(ITaxeableBaseStrategy):
    """
    Estrategia para calcular la base gravable de impuestos (subtotal - descuento).
    """

    def calculate_taxeable_base(self, context: InvoiceDetails) -> Decimal:
        context.taxable_base = Decimal(context.subtotal) - Decimal(context.discount or 0)
