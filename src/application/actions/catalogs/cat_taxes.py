from venv import logger
from sqlmodel import select

from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.repositories.base_repository import BaseRepository
from domain.utils.response_message import ErrorMessage


class CatTaxesRepository(BaseRepository):
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def get_tax_number(self, cat_tax_id):
        try:
            query = select(CatTaxes).where(CatTaxes.cat_tax_id == cat_tax_id)
            tax_number = self.session_manager.session.exec(query).first()
            return tax_number
        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return None