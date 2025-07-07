from sqlmodel import select
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_status import CatStatus
from domain.repositories.base_repository import BaseRepository
from domain.strategies.catalogs.cat_invoicetype_strategy import CatInvoiceTypeStrategy
from domain.utils.query_builder import QueryBuilder

class CatInvoiceTypeRepository(BaseRepository):
    def __init__(self, model_class, session):
        self.model_class = model_class
        self.model = model_class 
        self.session = session

    def perform_search(self, search_query):
        model_class = search_query.get("model_class")
        data = search_query.get("data")
        
        builder = QueryBuilder(model_class)
        builder.reset_query()

        strategy = CatInvoiceTypeStrategy()
        strategy.apply(builder, data, model_class)
        
        builder.add_select_columns(
            CatInvoicingTypes.cat_invoice_type_id,
            CatInvoicingTypes.name,
            CatInvoicingTypes.long_name,
            CatInvoicingTypes.short_name,
            CatStatus.name.label("object_status_id"),
            CatInvoicingTypes.created_by,
            CatInvoicingTypes.created_at,
            CatInvoicingTypes.updated_by,
            CatInvoicingTypes.updated_at,
        )
        query = builder.build()

        results = self.session.execute(query).mappings().all()
        return results