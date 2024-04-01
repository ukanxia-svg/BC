from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.strategies.catalogs.object_status_join_strategy import (
    CombinedStatusJoinStrategy,
)
from domain.strategies.query_strategy import QueryStrategy


class CatRegimenfiscalSatStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")

        query_builder = CombinedStatusJoinStrategy().apply(query_builder, model)

        query_builder.add_join(
            CatUsocfdiSat,
            model.cat_usocfdi_sat_id == CatUsocfdiSat.cat_usocfdi_sat_id,
            is_outer=True,
        )
        query_builder.add_join(
            CatRegimenfiscalSat,
            model.cat_regimenfiscal_sat_id
            == CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
            is_outer=True,
        )
        return query_builder
