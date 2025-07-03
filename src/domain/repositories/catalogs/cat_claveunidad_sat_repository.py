from sqlmodel import select
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_status import CatStatus
from domain.repositories.base_repository import BaseRepository
from domain.strategies.catalogs.cat_claveunidad_sat_strategy import CatClaveUnidadSatFilterStrategy
from domain.utils.query_builder import QueryBuilder

class CatClaveUnidadRepository(BaseRepository):
    def __init__(self, model_class, session):
        self.model_class = model_class
        self.model = model_class 
        self.session = session

    def perform_search(self, search_query):
        model_class = search_query.get("model_class")
        data = search_query.get("data")
        
        builder = QueryBuilder(model_class)
        builder.reset_query()

        strategy = CatClaveUnidadSatFilterStrategy()
        strategy.apply(builder, data, model_class)
        
        builder.add_select_columns(
            CatClaveunidadSat.cat_claveunidad_sat_id,
            CatClaveunidadSat.claveunidad_sat,
            CatClaveunidadSat.description,
            CatStatus.name.label("object_status_id"),
            CatClaveunidadSat.created_by,
            CatClaveunidadSat.created_at,
            CatClaveunidadSat.updated_by,
            CatClaveunidadSat.updated_at,
        )
        query = builder.build()

        results = self.session.execute(query).mappings().all()
        return results