from application.builders.invoices.InvoiceBuilder import InvoiceBuilder


class InvoiceDirector:
    def __init__(self, builder: InvoiceBuilder):
        self.builder = builder

    def dynamicBuild(self, steps: list[str]):
        for step in steps:
            method = getattr(self.builder, step, None)
            if callable(method):
                try:
                    method()
                except Exception as e:
                    print(f"[ERROR] Fallo el paso {step}: {str(e)}")
            else:
                print(f"[WARN] El paso {step} no existe en el builder.")
        return self.builder.build()
