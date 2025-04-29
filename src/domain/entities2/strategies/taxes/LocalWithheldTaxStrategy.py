from decimal import Decimal, ROUND_HALF_UP
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.strategies.interfaces.ITaxStrategy import ITaxStrategy

class LocalWithheldTaxStrategy(ITaxStrategy):
    """
    Estrategia para calcular un impuesto local retenido tipo TASA.
    """

    def calculate_tax(self, context: InvoiceDetails) -> Decimal:
        if context.local_tax_factor != "retenido":
            return

        if context.local_tax_factor == "tasa":
            importe = Decimal(context.subtotal)
            tasa = Decimal(context.local_tax_fee or 0)
            impuesto = (importe * tasa / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            context.local_tax_withheld = impuesto
