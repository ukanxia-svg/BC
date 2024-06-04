

from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.filter import FilterCompanySeries
from domain.repositories.catalogs.cat_series_repository import CatSeriesRepository
from infrastructure.session_manager import SessionManager


@register_action("billing-collect.cat-series.search.by.company.in")
def get_catalog_list(data, context):
    try:
        with SessionManager() as session_manager:
            filters = FilterCompanySeries(**data)
            repository = CatSeriesRepository(CatSeries, session_manager)
            return Ok(repository.get_series_by_company(filters))

    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
