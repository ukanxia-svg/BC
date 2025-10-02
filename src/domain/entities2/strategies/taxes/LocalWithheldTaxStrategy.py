from decimal import Decimal, ROUND_HALF_UP
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.strategies.interfaces.ITaxStrategy import ITaxStrategy
from domain.utils.constants import FactorType, TaxFlow

class LocalWithheldTaxStrategy(ITaxStrategy):
    """
    Estrategia para calcular un impuesto local retenido tipo TASA.
    Soporta dos formatos:
    1. Formato completo: con local_tax_type = "Retenido" y local_tax_factor = "Tasa"
    2. Formato legacy: solo con local_tax_factor (asume que es retenido)
    """

    def calculate_tax(self, context: InvoiceDetails) -> Decimal:
        if not context.local_tax_factor:
            return
        
        if context.local_tax_type:
            if context.local_tax_type.lower() != TaxFlow.WITHHELD.value.lower():
                return
            
        if context.local_tax_factor.lower() == FactorType.RATE.value.lower():
            importe = Decimal(context.subtotal)
            tasa = Decimal(context.local_tax_fee or 0)
            impuesto = (importe * tasa / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            context.local_tax_withheld = str(impuesto)
