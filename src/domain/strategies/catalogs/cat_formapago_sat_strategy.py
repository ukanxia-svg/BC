from domain.entities.catalogs.Subsidiary_formapago import SubsidiaryFormaPago
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.strategies.catalogs.object_status_join_strategy import CombinedStatusJoinStrategy
from domain.strategies.query_strategy import QueryStrategy


class CatFormaPagoSATStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            CatFormaPagoSat,
            model.cat_formapago_sat_id == CatFormaPagoSat.cat_formapago_sat_id,
            is_outer=True,
        )
        return query_builder

    
class CatFormaPagoSatFilterStrategy(QueryStrategy):
    def apply(self, query_builder, catalog, model_class=None):  
        if model_class is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        
        query_builder = CombinedStatusJoinStrategy().apply(query_builder, model_class)
        
        subsidiary_id = catalog.get("subsidiary_id") 
        status = catalog["object_status_id"] 
        
        query_builder.add_join(
            SubsidiaryFormaPago,
            model_class.cat_formapago_sat_id == SubsidiaryFormaPago.cat_formapago_sat_id,
            is_outer=True,
        )
        
        query_builder.add_condition(
            SubsidiaryFormaPago.subsidiary_id == subsidiary_id
        )
        query_builder.add_condition(
            SubsidiaryFormaPago.object_status_id == status
        )
        
        
        return query_builder
