from decimal import ROUND_HALF_UP, Decimal
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.strategies.interfaces.ITaxStrategy import ITaxStrategy

class TotalAmountStrategy(ITaxStrategy):
    """
    Estrategia para calcular el total de un detalle de factura:
    subtotal + IVA - IVA retenido - impuesto local - descuento + IEPS
    """

    def calculate_tax(self, context: InvoiceDetails) -> Decimal:
        taxable_base = Decimal(context.taxable_base or 0)
        iva = Decimal(context.iva_amount or 0)
        iva_retenido = Decimal(context.iva_amount_withheld or 0)
        impuesto_local = Decimal(context.local_tax_transferred or 0)
        ieps = Decimal(context.ieps_amount or 0)
        local_tax_withheld = Decimal(context.local_tax_withheld or 0)

        total = (taxable_base + iva - iva_retenido - local_tax_withheld - impuesto_local + ieps).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        context.total = str(total.quantize(Decimal('0.01')))
