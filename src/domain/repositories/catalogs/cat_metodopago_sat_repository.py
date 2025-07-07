from sqlmodel import select
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_status import CatStatus
from domain.repositories.base_repository import BaseRepository
from domain.strategies.catalogs.cat_metodopago_sat_strategy import CatMetodoPagoSatFilterStrategy
from domain.utils.query_builder import QueryBuilder

class CatMetodoPagoRepository(BaseRepository):
    def __init__(self, model_class, session):
        self.model_class = model_class
        self.model = model_class 
        self.session = session

    def perform_search(self, search_query):
        model_class = search_query.get("model_class")
        data = search_query.get("data")
        
        builder = QueryBuilder(model_class)
        builder.reset_query()

        strategy = CatMetodoPagoSatFilterStrategy()
        strategy.apply(builder, data, model_class)
        
        builder.add_select_columns(
            CatMetodoPagoSat.cat_metodopago_sat_id,
            CatMetodoPagoSat.metodopago_sat,
            CatMetodoPagoSat.name,
            CatMetodoPagoSat.short_name,
            CatMetodoPagoSat.long_name,
            CatStatus.name.label("object_status_id"),
            CatMetodoPagoSat.created_by,
            CatMetodoPagoSat.created_at,
            CatMetodoPagoSat.updated_by,
            CatMetodoPagoSat.updated_at,
        )
        query = builder.build()

        results = self.session.execute(query).mappings().all()
        return results