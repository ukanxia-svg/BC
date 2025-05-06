from domain.repositories.GeneralRepository.GeneralRepository import GeneralRepository
from infrastructure.mappers.InvoiceMapper import InvoiceMapper
from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities.invoice.invoices import Invoices as InvoiceModel
from domain.entities.invoice.invoice_fix_data import InvoiceFixData as InvoiceFixDataModel
from domain.entities.invoice.invoice_details import InvoiceDetails as InvoiceDetailsModel
from infrastructure.session_manager import SessionManager

class InvoicePersister:
    def __init__(self):
        with SessionManager() as session_manager:
              self.repository = GeneralRepository(None, session_manager)

    def save(self, aggregate: InvoiceAggregate):
        try:
            invoice_model = InvoiceMapper.to_invoice_model(aggregate.invoice)
            #fixed_data_model = InvoiceMapper.to_invoice_fix_data_model(aggregate.fixed_data)

            self.repository.create(invoice_model)
            #self.fixed_data_repo.create(fixed_data_model)

            for detail_dc in aggregate.details:
                detail_dc.invoice_id = invoice_model.invoice_id  # ensure FK is linked
                detail_model = InvoiceMapper.to_invoice_detail_model(detail_dc)
                self.repository.create(detail_model)

        except Exception as e:
            raise e
