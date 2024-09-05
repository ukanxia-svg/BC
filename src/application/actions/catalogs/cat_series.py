from result import Err, Ok
from sqlalchemy.exc import IntegrityError
import logging
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.filter import FilterCompanySeries
from domain.repositories.catalogs.cat_series_repository import CatSeriesRepository
from domain.utils.constants import ErrorCode
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)


@register_action("billing-collect.cat-series-by-company.search.in")
def get_catalog_list(data, context):
    try:
        with SessionManager() as session_manager:
            filters = FilterCompanySeries(**data)
            repository = CatSeriesRepository(CatSeries, session_manager)
        return Ok(repository.get_series_by_company(filters))

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)
