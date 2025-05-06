from decimal import Decimal
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.strategies.interfaces.ITaxStrategy import ITaxStrategy

class TotalAmountStrategy(ITaxStrategy):
    """
    Estrategia para calcular el total de un detalle de factura:
    subtotal + IVA - IVA retenido - impuesto local - descuento + IEPS
    """

    def calculate_tax(self, context: InvoiceDetails) -> Decimal:
        subtotal = Decimal(context.subtotal or 0)
        iva = Decimal(context.iva_amount or 0)
        iva_retenido = Decimal(context.iva_amount_withheld or 0)
        impuesto_local = Decimal(context.local_tax_transferred or 0)
        descuento = Decimal(context.discount or 0)
        ieps = Decimal(context.ieps_amount or 0)

        total = subtotal + iva - iva_retenido - impuesto_local - descuento + ieps
        context.total = str(total.quantize(Decimal('0.01')))
