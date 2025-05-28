from sqlmodel import Session
from domain.repositories.GeneralRepository.GeneralRepository import GeneralRepository
from infrastructure.mappers.InvoiceMapper import InvoiceMapper
from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities.invoice.invoices import Invoices as InvoiceModel
from domain.entities.invoice.invoice_fix_data import InvoiceFixData as InvoiceFixDataModel
from domain.entities.invoice.invoice_details import InvoiceDetails as InvoiceDetailsModel

class InvoicePersister:
    def __init__(self, session: Session):
        self._session = session
        self.repository = GeneralRepository(None, session)

    # TODO: Refactorizar función para que sea escalable y mover al infra/repository
    def save(self, aggregate: InvoiceAggregate):
        try:
            invoice_model = InvoiceMapper.to_invoice_model(aggregate.invoice)
            fixed_data_model = InvoiceMapper.to_invoice_fix_data_model(aggregate.fixed_data)
            electronic_postmark = InvoiceMapper.to_invoice_electronic_postmark_model(aggregate.electronic_postmark)
            invoice_classification = InvoiceMapper.to_invoice_classification_model(aggregate.classification)
            self.repository.create(invoice_model)
            self._session.flush()
            
            
            if aggregate.contracts:
                contract_invoice = InvoiceMapper.to_contract_invoice_model(aggregate.contracts)
                self.repository.create(contract_invoice)
            if len(aggregate.addendas_headers) > 0:
                registered_addenda_header = InvoiceMapper.to_invoice_addenda_header_model(aggregate.addendas_headers)
                self.repository.create(registered_addenda_header)

            for detail_dc in aggregate.details:
                detail_dc.invoice_id = invoice_model.invoice_id
                detail_model = InvoiceMapper.to_invoice_detail_model(detail_dc)
                self.repository.create(detail_model)
            
            self.repository.create(fixed_data_model)
            self.repository.create(invoice_classification)
            self.repository.create(electronic_postmark)

        except Exception as e:
            raise e
