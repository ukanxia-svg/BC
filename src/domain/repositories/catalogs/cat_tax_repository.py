from sqlmodel import select
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_type_tax import CatTypeTax

from domain.entities.catalogs.subsidiary_taxes import SubsidiaryTaxes
from domain.strategies.catalogs.cat_type_taxes_strategy import CatTypeTaxeStrategy
from domain.utils.query_builder import QueryBuilder
from ..base_repository import BaseRepository

class CatTaxesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)

    def perform_search(self, search_query):
        builder = QueryBuilder(self.model)
        builder.reset_query()

        strategy = CatTypeTaxeStrategy()
        strategy.apply(builder, self.model)

        if search_query:
            condition = (
                CatTaxes.name.ilike(f"%{search_query}%")
                | CatTaxes.long_name.ilike(f"%{search_query}%")
                | CatTaxes.short_name.ilike(f"%{search_query}%")
                | CatTaxes.name.ilike(f"%{search_query}%")
                | CatStatus.name.ilike(f"%{search_query}%")
            )
            builder.add_condition(condition)

        builder.add_select_columns(
            CatTaxes.cat_tax_id,
            CatTaxes.name,
            CatTaxes.long_name,
            CatTaxes.tax_percentage,
            CatTaxes.tax_number,
            CatTaxes.cat_type_tax_id,
            CatTypeTax.long_name.label("cat_type_tax_name"),
            CatStatus.name.label("object_status_id"),
            CatTaxes.created_by,
            CatTaxes.created_at,
            CatTaxes.updated_by,
            CatTaxes.updated_at,
        )
        query = builder.build()

        results = self.session.execute(query).mappings().all()
        return results
    
    def get_tax_by_subsidiary(self, filter):
        query = select(
            CatTaxes.cat_tax_id,
            CatTaxes.cat_type_tax_id,
            CatTaxes.tax_number,
            CatTaxes.tax_percentage,
            CatTaxes.name,
            CatTaxes.short_name,
            CatTaxes.long_name,
            CatTaxes.object_status_id
        ).join(
            CatTaxes, CatTaxes.cat_tax_id == SubsidiaryTaxes.cat_tax_id
        ).where(
            SubsidiaryTaxes.subsidiary_id == filter.get("subsidiary_id")
        ).where(
            SubsidiaryTaxes.object_status_id == filter.get("object_status_id")
        )
        
        cat_type_tax_id = filter.get("cat_type_tax_id")
        if cat_type_tax_id:
            query = query.where(CatTaxes.cat_type_tax_id == cat_type_tax_id)
        
        query = query.select_from(SubsidiaryTaxes)
        return self.session.session.execute(query).all()
    
    def get_tax_by_type_tax_id(self, cat_type_tax_id):
        query = select(
            CatTaxes.cat_tax_id,
            CatTaxes.cat_type_tax_id,
            CatTaxes.name,
            CatTaxes.tax_number,
            CatTaxes.tax_percentage,
            CatTaxes.short_name,
            CatTaxes.long_name,
            CatTaxes.object_status_id
        ).where(
            CatTaxes.cat_type_tax_id == cat_type_tax_id
        )

        result = self.session.session.execute(query).all()

        keys = [
            "cat_tax_id",
            "cat_type_tax_id",
            "name",
            "tax_number",
            "tax_percentage",
            "short_name",
            "long_name",
            "object_status_id"
        ]
        
        return [dict(zip(keys, row)) for row in result]