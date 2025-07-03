from domain.entities.catalogs.Subsidiary_motivocancelacion import SubsidiaryMotivoCancelacion
from domain.strategies.catalogs.object_status_join_strategy import CombinedStatusJoinStrategy
from domain.strategies.query_strategy import QueryStrategy


class CatMotivoCancelacionStrategy(QueryStrategy):
    def apply(self, query_builder, catalog, model_class=None):  
        if model_class is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        
        query_builder = CombinedStatusJoinStrategy().apply(query_builder, model_class)
        
        subsidiary_id = catalog.get("subsidiary_id") 
        status = catalog["object_status_id"] 
        
        query_builder.add_join(
            SubsidiaryMotivoCancelacion,
            model_class.cat_motivocancelacion_sat_id == SubsidiaryMotivoCancelacion.cat_motivocancelacion_sat_id,
            is_outer=True,
        )
        
        query_builder.add_condition(
            SubsidiaryMotivoCancelacion.subsidiary_id == subsidiary_id
        )
        query_builder.add_condition(
            SubsidiaryMotivoCancelacion.object_status_id == status
        )
        
        
        return query_builder
