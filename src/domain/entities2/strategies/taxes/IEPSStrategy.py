from decimal import Decimal, ROUND_HALF_UP
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.strategies.interfaces.ITaxStrategy import ITaxStrategy

class IEPSStrategy(ITaxStrategy):
    """
    Estrategia para calcular el IEPS considerando posibles descuentos.
    """

    def calculate_tax(self, context: InvoiceDetails ) -> Decimal:
        """
        Calcula el IEPS basado en el importe y tasa, restando el descuento si aplica.

        :param amount: Importe base del producto.
        :param ieps_rate: Tasa de IEPS a aplicar (ej. 8.0).
        :param discount: Descuento aplicado (opcional).
        :return: Monto del IEPS calculado, redondeado a 2 decimales.
        """
        ieps = Decimal(context.taxable_base) * Decimal(context.ieps_amount)
        context.ieps_amount = str(ieps.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
