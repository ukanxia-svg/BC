from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.strategies.catalogs.cat_sansa_rates_strategy import CatSansaRatesStrategy
from domain.utils.query_builder import QueryBuilder
from ..base_repository import BaseRepository
from sqlalchemy import cast, String
from sqlmodel import func, select


class CatSansaRatesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)

    def get_cat_sansa_rate_by_id(self, cat_sansa_rate_id: str):
        query = select(CatSansaRates).where(CatSansaRates.cat_sansa_rate_id == cat_sansa_rate_id)
        with self.session.session.no_autoflush:
            return self.session.session.exec(query).one()

    def perform_search(self, search_query):
        builder = QueryBuilder(self.model)
        builder.reset_query()

        strategy = CatSansaRatesStrategy()
        strategy.apply(builder, self.model)
        builder.add_join(CatMonedaSat, self.model.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id, is_outer=True)

        if search_query:
            condition = (
                CatSansaRates.name.ilike(f"%{search_query}%")
                | cast(CatSansaRates.flight_hour, String).ilike(f"%{search_query}%")
                | cast(CatSansaRates.hour_delay, String).ilike(f"%{search_query}%")
                | cast(CatSansaRates.discount, String).ilike(f"%{search_query}%")
                | cast(CatSansaRates.luggage, String).ilike(f"%{search_query}%")
                | cast(CatSansaRates.weight, String).ilike(f"%{search_query}%")
                | cast(CatSansaRates.overnight, String).ilike(f"%{search_query}%")
            )
            builder.add_condition(condition)

        builder.add_select_columns(
            CatSansaRates.cat_sansa_rate_id,
            CatSansaRates.name,
            CatSansaRates.flight_hour,
            CatSansaRates.hour_delay,
            CatSansaRates.discount,
            CatSansaRates.luggage,
            CatSansaRates.weight,
            CatSansaRates.overnight,
            # CatSansaRates.pernocta,
            CatMonedaSat.long_name.label("cat_moneda_sat_name"),
            CatMonedaSat.cat_moneda_sat_id,
            CatStatus.name.label("object_status_id"),
            CatSansaRates.created_by,
            CatSansaRates.created_at,
            CatSansaRates.updated_by,
            CatSansaRates.updated_at,
        )
        query = builder.build()

        results = self.session.exec(query).mappings().all()
        return results
