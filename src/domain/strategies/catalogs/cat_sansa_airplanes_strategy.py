from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.entities.catalogs.cat_sansa_tripulations import CatSansaTripulations
from domain.entities.invoice.flight_plan import FlightPlan
from domain.strategies.catalogs.object_status_join_strategy import (
    CombinedStatusJoinStrategy,
)
from domain.strategies.query_strategy import QueryStrategy


class CatSansaAirplanesStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")

        query_builder = CombinedStatusJoinStrategy().apply(query_builder, model)

        # query_builder.add_join(
        #     FlightPlan,
        #     model.cat_sansa_rate_id == FlightPlan.cat_sansa_rate_id,
        #     is_outer=True,
        # )
        query_builder.add_join(
            CatSansaTripulations,
            model.cat_sansa_tripulation_id
            == CatSansaTripulations.cat_sansa_tripulation_id,
            is_outer=True,
        )
        return query_builder
