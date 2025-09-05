from dataclasses import asdict
import logging
from application.Mappers.output.invoice.accountingMapper import accountingMapper
from application.builders.invoices.InvoiceBuilder import InvoiceBuilder
from application.events_manager import DOMAIN_EVENTS
from application.persisters.invoice_persister import InvoicePersister
from application.services.orchestrators.invoice_director import InvoiceDirector
from domain.utils.constants import Subsidiaries
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.mock.config import BUILD_FLOW_CONFIG

logger = logging.getLogger(__name__)

class CreateInvoiceUseCase:
    def __init__(self, repositories: dict):
        self.repositories = repositories

    def execute(self, data: dict, context: dict):
        email = context["email"]
        results = []

        for invoice_data in data.get("invoice", []):
            try:
                subsidiary_id = invoice_data.get("subsidiary_id", Subsidiaries.NACIONAL.value)
                
                invoice_data["email"] = email
                # 1. Crear el builder
                builder = InvoiceBuilder(invoice_data, self.repositories)

                # 2. Obtener flujo de pasos según la subsidiaria
                sections = BUILD_FLOW_CONFIG.get(subsidiary_id, BUILD_FLOW_CONFIG.get("DEFAULT", []))

                # 3. Ejecutar pasos con el director
                director = InvoiceDirector(builder)
                aggregate = director.dynamicBuild(sections)

                # 4. Persistir datos en la BD
                persister = InvoicePersister(session=context["session"], repositories=self.repositories)
                persister.save(aggregate)
                
				# 5. Envio de data a domain events
                #output_accounting = deep_type_to_string(accountingMapper(data=data, agg=aggregate))
                DOMAIN_EVENTS[context["event"]][0]["data"] = deep_type_to_string(asdict(aggregate.xml))
                #DOMAIN_EVENTS[context["event"]][1]["data"] = output_accounting
                results.append(f"Invoice created successfully: {str(aggregate.electronic_postmark.tracking_folio)}")

            except Exception as e:
                logger.error(f"Error creating invoice: {context['request_id']}, {invoice_data['invoice_id']} {str(e)}")
                raise ValueError(f"Error al generar la factura {invoice_data['invoice_id']}")

        return results
