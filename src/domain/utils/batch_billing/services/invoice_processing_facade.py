from domain.utils.batch_billing.services.invoice_validation_builder import InvoiceValidationBuilder
from domain.utils.batch_billing.validation_strategies.product_service_validation import ProductServiceValidation
from domain.utils.batch_billing.validation_strategies.tax_number_validation import TaxNumberValidation


class InvoiceProcessingFacade:
    def process_invoice(self, session, invoice):
        builder = InvoiceValidationBuilder(session)
        builder.add_strategy(ProductServiceValidation())
        builder.add_strategy(TaxNumberValidation())

        errors = builder.execute_validations(invoice)
        return errors, invoice
