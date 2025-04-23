from application.builders.InvoiceBuilderFactory import InvoiceBuilderFactory
from application.factories.repositoryFactory import create_repository_bundle
from application.persisters.invoice_persister import InvoicePersister
from domain.utils.constants import Subsidiaries


class CreateInvoiceUseCase:
    def __init__(self):
        self.repositories = create_repository_bundle()

    def execute(self, data: dict, context: dict):
        email = context["email"]
        subidiary_id = data.get("subsidiary_id", Subsidiaries.NACIONAL)
        results = []

        for factura_data in data.get("invoice", []):
            try:
                builder = InvoiceBuilderFactory.create(
                    subidiary_id, factura_data, email, self.repositories
                )

				# Nacional invoices
                aggregate = (
                    builder
                    .with_fixed_data()
                    .with_details()
                    .with_classification()
                )

                InvoicePersister(self.repositories).save(aggregate)
                
				# Mandar data a los eventos de dominios
                results.append(f"Factura creada: {aggregate.invoice.invoice_id}")

            except Exception as e:
                self.repositories["session"].session.rollback()
                results.append(f"Error en factura: {str(e)}")

        return results