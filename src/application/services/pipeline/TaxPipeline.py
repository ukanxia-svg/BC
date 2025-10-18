from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.strategies.interfaces.ITaxStrategy import ITaxStrategy

class TaxPipeline:
    def __init__(self):
        self.steps: list[ITaxStrategy] = []

    def add_strategy(self, strategy: ITaxStrategy):
        self.steps.append(strategy)

    def execute(self, context: InvoiceDetails):
        for strategy in self.steps:
            strategy.calculate_tax(context)
            
