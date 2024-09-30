class InvoiceValidationBuilder:
    def __init__(self, session):
        self.session = session
        self.strategies = []

    def add_strategy(self, strategy):
        self.strategies.append(strategy)
        return self

    def execute_validations(self, invoice):
        errors = []
        for strategy in self.strategies:
            errors.extend(strategy.validate(invoice, self.session))
        return errors
