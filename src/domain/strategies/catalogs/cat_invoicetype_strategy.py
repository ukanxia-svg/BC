from domain.entities.invoice.subsidiary_invoice_types import SubsidiaryInvoiceTypes
from domain.strategies.catalogs.object_status_join_strategy import CombinedStatusJoinStrategy
from domain.strategies.query_strategy import QueryStrategy


class CatInvoiceTypeStrategy(QueryStrategy):
    def apply(self, query_builder, catalog, model_class=None):  
        if model_class is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        
        query_builder = CombinedStatusJoinStrategy().apply(query_builder, model_class)
        
        subsidiary_id = catalog.get("subsidiary_id") 
        status = catalog["object_status_id"] 
        
        query_builder.add_join(
            SubsidiaryInvoiceTypes,
            model_class.cat_invoice_type_id == SubsidiaryInvoiceTypes.cat_invoice_type_id,
            is_outer=True,
        )
        
        query_builder.add_condition(
            SubsidiaryInvoiceTypes.subsidiary_id == subsidiary_id
        )
        query_builder.add_condition(
            SubsidiaryInvoiceTypes.object_status_id == status
        )
        
        
        return query_builder
