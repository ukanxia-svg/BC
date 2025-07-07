from domain.entities.catalogs.Subsidiary_metodopago import SubsidiaryMetodoPago
from domain.strategies.catalogs.object_status_join_strategy import CombinedStatusJoinStrategy
from domain.strategies.query_strategy import QueryStrategy


class CatMetodoPagoSatFilterStrategy(QueryStrategy):
    def apply(self, query_builder, catalog, model_class=None):  
        if model_class is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        
        query_builder = CombinedStatusJoinStrategy().apply(query_builder, model_class)
        
        subsidiary_id = catalog.get("subsidiary_id") 
        status = catalog["object_status_id"] 
        
        query_builder.add_join(
            SubsidiaryMetodoPago,
            model_class.cat_metodopago_sat_id == SubsidiaryMetodoPago.cat_metodopago_sat_id,
            is_outer=True,
        )
        
        query_builder.add_condition(
            SubsidiaryMetodoPago.subsidiary_id == subsidiary_id
        )
        query_builder.add_condition(
            SubsidiaryMetodoPago.object_status_id == status
        )
        
        
        return query_builder
