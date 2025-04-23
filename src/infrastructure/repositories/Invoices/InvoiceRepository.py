from domain.repositories.invoice_repository import InvoiceRepository
from application.Mappers.InvoiceMapper import InvoiceMapper
from domain.entities.invoice.invoices import Invoices as InvoiceModel

class SQLModelInvoiceRepository(InvoiceRepository):
    def __init__(self, session):
        self.session = session

    def insert(self, invoice):
        model = InvoiceMapper.to_model(invoice)
        self.session.add(model)
