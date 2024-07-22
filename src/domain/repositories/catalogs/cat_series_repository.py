from sqlmodel import select
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.companies.company import Company
from domain.entities.catalogs.cat_documents_type import CatDocumentsType
from domain.entities.filter import FilterCompanySeries
from domain.strategies.catalogs.object_status_join_strategy import (
    CombinedStatusJoinStrategy,
)
from domain.utils.query_builder import QueryBuilder
from ..base_repository import BaseRepository
from sqlalchemy import cast, String


class CatSeriesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)

    def perform_search(self, search_query):
        builder = QueryBuilder(self.model)
        builder.reset_query()

        CombinedStatusJoinStrategy().apply(builder, self.model)

        if search_query:
            condition = (
                CatSeries.name.ilike(f"%{search_query}%") |
                cast(CatSeries.short_name, String).ilike(f"%{search_query}%") |
                cast(CatSeries.long_name, String).ilike(f"%{search_query}%")
            )
            builder.add_condition(condition)

        builder.add_join(
            Company,
            self.model.company_id == Company.company_id,
            is_outer=True,
        )

        builder.add_join(
            CatDocumentsType,
            self.model.cat_document_type_id == CatDocumentsType.cat_document_type_id,
            is_outer=True,
        )

        builder.add_select_columns(
            CatSeries.cat_serie_id,
            CatSeries.name,
            CatSeries.short_name,
            CatSeries.long_name,
            CatSeries.sender_address_id,
            CatSeries.is_electronic,
            CatSeries.company_id,
            Company.name.label("company_name"),
            CatSeries.subsidiary_id,
            CatSeries.cat_document_type_id,
            CatDocumentsType.name.label("cat_document_type_name"),
            CatStatus.name.label("object_status_id"),
        )
        query = builder.build()
        results = self.session.execute(query).mappings().all()
        return results
    
    def get_series_by_company(self, filters: FilterCompanySeries):
        query = (
            select(CatSeries.cat_document_type_id, CatSeries.name, CatSeries.object_status_id,
                   CatSeries.is_electronic, CatSeries.cat_serie_id, CatSeries.sender_address_id).where(CatSeries.company_id == filters.company_id)
        )

        if filters.cat_document_type_id:
            query = query.where(CatSeries.cat_document_type_id == filters.cat_document_type_id)
        if filters.is_electronic:
            query = query.where(CatSeries.is_electronic == filters.is_electronic)
        if filters.object_status_id:
            query = query.where(CatSeries.object_status_id == filters.object_status_id)
        if(filters.subsidiary_id):
            query = query.where(CatSeries.subsidiary_id == filters.subsidiary_id)
        
        results = self.session.session.exec(query).all()
        series = []
        for result in results:
            series.append({
                "cat_serie_id": result.cat_serie_id, "cat_document_type_id": result.cat_document_type_id, "name": result.name, "object_status_id": result.object_status_id, "is_electronic": result.is_electronic, "sender_address_id": result.sender_address_id
                })
        return series