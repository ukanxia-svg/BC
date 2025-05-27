import logging
from sqlmodel import Session
from application.Mappers.xml.InvoiceMapper import InvoiceMapper
from domain.ports.repositories.invoice_repository_port import InvoiceRepositoryPort

logger = logging.getLogger(__name__)

class InvoiceRepository(InvoiceRepositoryPort):
    def __init__(self, session: Session):
        self.session = session

    def insert(self, invoice):
        model = InvoiceMapper.to_model(invoice)
        self.session.add(model)