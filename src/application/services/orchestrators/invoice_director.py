import logging

from application.builders.invoices.invoice_builder import InvoiceBuilder

logger = logging.getLogger(__name__)

class InvoiceDirector:
    def __init__(self, builder: InvoiceBuilder):
        self.builder = builder

    def dynamic_build(self, steps: list[str]):
        for step in steps:
            method = getattr(self.builder, step, None)
            if callable(method):
                try:
                    method()
                except Exception as e:
                    logger.error(f"Error executing step '{step}': {str(e)}")
                    raise ValueError(f"Error executing step '{step}': {str(e)}")
        return self.builder.build()
