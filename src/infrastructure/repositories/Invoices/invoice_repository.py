import logging
from sqlmodel import Session
from domain.repositories.GeneralRepository.GeneralRepository import GeneralRepository

logger = logging.getLogger(__name__)

class InvoiceRepository(GeneralRepository):
    def __init__(self, session: Session):
        super().__init__(session)
        self.session = session