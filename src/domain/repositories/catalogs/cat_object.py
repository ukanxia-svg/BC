

from sqlmodel import select
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.filter import FilterStatusByObject
from domain.repositories.base_repository import BaseRepository

class CatObjectRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.session_manager = session

    def get_status_by_objects(self, filter: FilterStatusByObject):
        query = select(ObjectStatus).where(ObjectStatus.cat_object_id == filter.cat_object_id)
        results = self.session.session.exec(query).all()
        final_results = []
        for result in results:
            final_results.append({
                "object_status_id": result.object_status_id,
                "object_name": result.objects.long_name,
                "status_name": result.cat_status.long_name,
            })
        return final_results
