from domain.entities.catalogs.cat_clave_unidad_subsidiary import CatClaveunidadSubsidiary
from domain.strategies.catalogs.object_status_join_strategy import CombinedStatusJoinStrategy
from domain.strategies.query_strategy import QueryStrategy


class CatClaveUnidadSatFilterStrategy(QueryStrategy):
    def apply(self, query_builder, catalog, model_class=None):  
        if model_class is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        
        query_builder = CombinedStatusJoinStrategy().apply(query_builder, model_class)
        
        subsidiary_id = catalog.get("subsidiary_id") 
        status = catalog["object_status_id"] 
        
        query_builder.add_join(
            CatClaveunidadSubsidiary,
            model_class.cat_claveunidad_sat_id == CatClaveunidadSubsidiary.cat_clave_unidad_sat_id,
            is_outer=True,
        )
        
        query_builder.add_condition(
            CatClaveunidadSubsidiary.subsidiary_id == subsidiary_id
        )
        query_builder.add_condition(
            CatClaveunidadSubsidiary.object_status_id == status
        )
        
        
        return query_builder
