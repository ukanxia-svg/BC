from decimal import Decimal
from domain.entities2.strategies.interfaces.ITaxStrategy import ITaxStrategy


class TaxCalculator:
    def __init__(self, strategy: ITaxStrategy):
        self._strategy = strategy

    def setStrategy(self, strategy: ITaxStrategy):
        self._strategy = strategy

    def executeStrategy(self, amount: Decimal, tax_rate: Decimal)-> Decimal:
        """
        Ejecuta la estrategia de cálculo de impuestos.

        :param amount: Monto sobre el cual se calculará el impuesto.
        :param tax_rate: Tasa de impuesto a aplicar.
        :return: Monto del impuesto calculado.
        """
        return self._strategy.calculate_tax(amount, tax_rate)
