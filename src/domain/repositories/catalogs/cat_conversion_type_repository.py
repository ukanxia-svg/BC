from sqlmodel import select
from domain.entities.catalogs.cat_conversion_type import cat_conversion_type
from domain.entities.filter import FilterConversionType
from domain.repositories.base_repository import BaseRepository
from typing import Optional
class Conversion_Type_Repository(BaseRepository):
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    

    def search_conversion_type(self, filters: Optional[FilterConversionType] = None):
        if filters.cat_conversion_type_id != None:
            query = select(cat_conversion_type).where(cat_conversion_type.cat_conversion_type_id == filters.cat_conversion_type_id)
        else:
            query = select(cat_conversion_type)
     
        results = self.session_manager.session.exec(query).all()

        return results