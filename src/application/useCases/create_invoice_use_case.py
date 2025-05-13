from sqlmodel import Session
from application.builders.invoices.InvoiceBuilder import InvoiceBuilder
from application.persisters.invoice_persister import InvoicePersister
from application.services.orchestrators.invoice_director import InvoiceDirector
from domain.ports.repositories.invoice_repository_port import InvoiceRepositoryPort
from domain.repositories.GeneralRepository.GeneralRepository import GeneralRepository
from domain.utils.constants import Subsidiaries
from infrastructure.mock.config import BUILD_FLOW_CONFIG


class CreateInvoiceUseCase:
    def __init__(self, repository: InvoiceRepositoryPort):
        self.repository = repository

    def execute(self, data: dict, context: dict):
        email = context["email"]
        results = []

        for invoice_data in data.get("invoice", []):
            try:
                subsidiary_id = invoice_data.get("subsidiary_id", Subsidiaries.NACIONAL)
                
                invoice_data["email"] = email
                
                # 1. Crear el builder
                builder = InvoiceBuilder(invoice_data, self.repository)

                # 2. Obtener flujo de pasos según la subsidiaria
                sections = BUILD_FLOW_CONFIG.get(subsidiary_id, [])

                # 3. Ejecutar pasos con el director
                director = InvoiceDirector(builder)
                aggregate = director.dynamicBuild(sections)

                # 4. Persistir datos en la BD
                persister = InvoicePersister()
                persister.save(aggregate)
                
				# 5. Envio de data a domain events

                results.append(f"Factura creada: {aggregate.invoice.invoice_id}")

            except Exception as e:
                results.append(f"Error en factura: {str(e)}")

        return results
