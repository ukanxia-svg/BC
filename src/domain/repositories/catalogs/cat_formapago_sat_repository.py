from sqlmodel import select
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_status import CatStatus
from domain.repositories.base_repository import BaseRepository
from domain.strategies.catalogs.cat_formapago_sat_strategy import CatFormaPagoSatFilterStrategy
from domain.utils.query_builder import QueryBuilder

class CatFormaPagoRepository:
    def __init__(self, session_manager):
        self.session = session_manager.session

    def get_id_by_short_name(self, short_name: str):
        return self.session.execute(
            select(CatFormaPagoSat.cat_formapago_sat_id)
            .where(
                CatFormaPagoSat.short_name == short_name.strip().upper(),
                CatFormaPagoSat.formapago_sat.isnot(None)
            )
            .limit(1)
        ).scalar_one_or_none()
        
class CatFormaPagoFilterRepository(BaseRepository): 
    def __init__(self, model_class, session):
        self.model_class = model_class
        self.model = model_class 
        self.session = session

    def perform_search(self, search_query):
        model_class = search_query.get("model_class")
        data = search_query.get("data")
        
        builder = QueryBuilder(model_class)
        builder.reset_query()

        strategy = CatFormaPagoSatFilterStrategy()
        strategy.apply(builder, data, model_class)
        
        builder.add_select_columns(
            CatFormaPagoSat.cat_formapago_sat_id,
            CatFormaPagoSat.formapago_sat,
            CatFormaPagoSat.name,
            CatFormaPagoSat.short_name,
            CatFormaPagoSat.long_name,
            CatStatus.name.label("object_status_id"),
            CatFormaPagoSat.created_by,
            CatFormaPagoSat.created_at,
            CatFormaPagoSat.updated_by,
            CatFormaPagoSat.updated_at,
        )
        query = builder.build()

        results = self.session.execute(query).mappings().all()
        return results