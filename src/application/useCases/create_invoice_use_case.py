from application.builders.invoices.InvoiceBuilder import InvoiceBuilder
from application.factories.repositoryFactory import create_repository_bundle
from application.persisters.invoice_persister import InvoicePersister
from application.services.orchestrators.invoice_director import InvoiceDirector
from domain.utils.constants import Subsidiaries
from infrastructure.mock.config import BUILD_FLOW_CONFIG


class CreateInvoiceUseCase:
    def __init__(self):
        self.repositories = create_repository_bundle()

    def execute(self, data: dict, context: dict):
        email = context["email"]
        subsidiary_id = data.get("subsidiary_id", Subsidiaries.NACIONAL)
        results = []

        for factura_data in data.get("invoice", []):
            try:
                
				# 1. Crear el builder
                builder = InvoiceBuilder(factura_data, self.repositories)

                # 2. Obtener flujo de pasos según la subsidiaria
                sections = BUILD_FLOW_CONFIG.get(subsidiary_id, [])

                # 3. Ejecutar pasos con el director
                director = InvoiceDirector(builder)
                aggregate = director.dynamicBuild(sections)

                # 4. Persistir
                InvoicePersister(self.repositories).save(aggregate)
                
				# 5. Envio de data a domain events

                results.append(f"Factura creada: {aggregate.invoice.invoice_id}")

            except Exception as e:
                self.repositories["session"].session.rollback()
                results.append(f"Error en factura: {str(e)}")

        return results
