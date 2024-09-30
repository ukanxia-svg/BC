from typing import List
from domain.entities.catalogs.object_status import ObjectStatus
from domain.repositories.base_repository import BaseRepository
from sqlalchemy import MetaData, select, update
from domain.utils.status_enums import Generico

class ObjectStatusRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.session_manager = session

    def object_status_add(self, object_status: ObjectStatus):
            self.session_manager.session.add(object_status)
            self.session_manager.session.flush()

    def object_status_update(self, object_status: ObjectStatus):
        query = update(ObjectStatus).where(ObjectStatus.object_status_id == object_status.object_status_id).values(
            cat_object_id = object_status.cat_object_id,
            cat_status_id = object_status.cat_status_id,
            object_status_id = object_status.object_status_id,
            updated_by = object_status.updated_by,
            updated_at = object_status.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()
    
    def query(self, query):
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()
        
    def list(self, query):
        response = self.session_manager.session.exec(query)
        return response.all()
    