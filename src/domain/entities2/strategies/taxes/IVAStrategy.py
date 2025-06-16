from decimal import Decimal, ROUND_HALF_UP
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.strategies.interfaces.ITaxStrategy import ITaxStrategy

class IVAStrategy(ITaxStrategy):
    """
    Estrategia para calcular el IVA considerando descuentos e IEPS trasladado.
    """

    def calculate_tax(self, context: InvoiceDetails ) -> Decimal:
        """
        Calcula el IVA basado en la cantidad dada, IEPS si existen.

        :param amount: Monto base antes de descuento (importe del concepto).
        :param tax_rate: Tasa de IVA a aplicar (ej. 16.0).
        :param discount: Descuento aplicado al concepto (si aplica).
        :param ieps_amount: Monto de IEPS trasladado (si aplica).
        :return: Monto del IVA calculado.
        """
        # Base conforme al Anexo 20: (Importe - Descuento) + IEPS trasladado
        base = (Decimal(context.taxable_base) + Decimal(context.ieps_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        iva = base * Decimal(context.iva_tax_number or '0.00')
        context.iva_amount = str(iva.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
