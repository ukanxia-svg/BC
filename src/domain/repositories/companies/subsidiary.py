from domain.repositories.base_repository import BaseRepository
from domain.utils.constants import Subsidiaries
from sqlalchemy import MetaData


class SubsidiariesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def subsidiary_add(self,subsidiary: Subsidiaries):
        self.session_manager.add(subsidiary)
        self.session_manager.flush()