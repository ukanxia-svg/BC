from sqlmodel import select
from domain.entities.catalogs.cat_motivocancelacion_sat import CatMotivocancelacionSat
from domain.entities.catalogs.cat_status import CatStatus
from domain.repositories.base_repository import BaseRepository
from domain.strategies.catalogs.cat_motivocancelacion_strategy import CatMotivoCancelacionStrategy
from domain.utils.query_builder import QueryBuilder

class CatMotivoCancelacionRepository(BaseRepository):
    def __init__(self, model_class, session):
        self.model_class = model_class
        self.model = model_class 
        self.session = session

    def perform_search(self, search_query):
        model_class = search_query.get("model_class")
        data = search_query.get("data")
        
        builder = QueryBuilder(model_class)
        builder.reset_query()

        strategy = CatMotivoCancelacionStrategy()
        strategy.apply(builder, data, model_class)
        
        builder.add_select_columns(
            CatMotivocancelacionSat.cat_motivocancelacion_sat_id,
            CatMotivocancelacionSat.motivocancelacion_sat,
            CatMotivocancelacionSat.description,
            CatStatus.name.label("object_status_id"),
            CatMotivocancelacionSat.created_by,
            CatMotivocancelacionSat.created_at,
            CatMotivocancelacionSat.updated_by,
            CatMotivocancelacionSat.updated_at,
        )
        query = builder.build()

        results = self.session.execute(query).mappings().all()
        return results