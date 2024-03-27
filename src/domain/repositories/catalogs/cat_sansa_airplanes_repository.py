from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.entities.catalogs.cat_sansa_tripulations import CatSansaTripulations
from domain.entities.catalogs.cat_sansa_airplanes import CatSansaAirplanes
from domain.strategies.catalogs.cat_sansa_airplanes_strategy import (
    CatSansaAirplanesStrategy,
)
from domain.utils.query_builder import QueryBuilder
from ..base_repository import BaseRepository
from sqlalchemy import cast, String


class CatSansaAirplanesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)

    def perform_search(self, search_query):
        builder = QueryBuilder(self.model)
        builder.reset_query()

        strategy = CatSansaAirplanesStrategy()
        strategy.apply(builder, self.model)

        if search_query:
            condition = (
                CatSansaAirplanes.name.ilike(f"%{search_query}%")
                | cast(CatSansaAirplanes.register, String).ilike(f"%{search_query}%")
                | cast(CatSansaAirplanes.fitted_maximum, String).ilike(
                    f"%{search_query}%"
                )
                | cast(CatSansaAirplanes.cost_center, String).ilike(f"%{search_query}%")
            )
            builder.add_condition(condition)

        builder.add_select_columns(
            CatSansaAirplanes.cat_sansa_airplane_id,
            CatSansaAirplanes.name,
            CatSansaAirplanes.register,
            CatSansaAirplanes.fitted_maximum,
            CatSansaAirplanes.cost_center,
            CatSansaTripulations.name.label("cat_sansa_tripulation_id"),
            CatSansaTripulations.cat_sansa_tripulation_id,
            CatSansaRates.name.label("cat_sansa_rate_name"),
            CatSansaRates.name.cat_sansa_rate_id,
            CatStatus.name.label("object_status_id"),
            CatSansaAirplanes.created_by,
            CatSansaAirplanes.created_at,
            CatSansaAirplanes.updated_by,
            CatSansaAirplanes.updated_at,
        )
        query = builder.build()

        results = self.session.execute(query).mappings().all()
        return results
