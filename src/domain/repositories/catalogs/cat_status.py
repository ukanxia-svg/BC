from sqlalchemy import MetaData, update
from sqlmodel import select
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.filter import FilterStatusByObject
from domain.repositories.base_repository import BaseRepository

class CatStatusRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def cat_status_add(self, cat_status : CatStatus):
        self.session_manager.session.add(cat_status)
        self.session_manager.session.flush()

    def cat_status_update(self, cat_status: CatStatus):
        query = update(CatStatus).where(CatStatus.cat_status_id == cat_status.cat_status_id).values(
                name = cat_status.name,
                short_name = cat_status.short_name,
                long_name = cat_status.long_name,
                updated_by = cat_status.updated_by,
                updated_at = cat_status.updated_at
            )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()
