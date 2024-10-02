from sqlalchemy import update
from sqlmodel import select
from domain.entities.catalogs.cat_object import CatObjects
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.filter import FilterStatusByObject
from domain.repositories.base_repository import BaseRepository

class CatObjectRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.session_manager = session

    def get_status_by_objects(self, filter: FilterStatusByObject):
        query = select(ObjectStatus.object_status_id, CatObjects.long_name.label("Cat_object_name"), CatStatus.long_name.label("Cat_status_name")).join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id).join(CatObjects, ObjectStatus.cat_object_id == CatObjects.cat_object_id).where(ObjectStatus.cat_object_id == filter.cat_object_id)
        results = self.session.session.exec(query).all()
        final_results = []
        for result in results:
            final_results.append({
                "object_status_id": result.object_status_id,
                "object_name": result.Cat_object_name,
                "status_name": result.Cat_status_name,
            })
        return final_results

    def cat_object_add(self, cat_objects: CatObjects):
        self.session_manager.session.add(cat_objects)
        self.session_manager.session.flush()

    def cat_object_update(self, cat_objects: CatObjects):
        query = update(CatObjects).where(CatObjects.cat_object_id == cat_objects.cat_object_id).values(
                name = cat_objects.name,
                short_name = cat_objects.short_name,
                long_name = cat_objects.long_name,
                updated_by = cat_objects.updated_by,
                updated_at = cat_objects.updated_at
            )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()
    
    def query(self, query):
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()
        
    def list(self, query):
        response = self.session_manager.session.exec(query)
        return response.all()
    
    def insert(self, obj):
        self.session.add(obj)
        self.session.commit()
    
    def add(self, entity):
        self.session.add(entity)