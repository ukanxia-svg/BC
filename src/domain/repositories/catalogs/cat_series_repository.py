from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.companies.company import Company
from domain.entities.catalogs.cat_documents_type import CatDocumentsType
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
