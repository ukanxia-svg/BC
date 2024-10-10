

from result import Err, Ok
from sqlalchemy.exc import IntegrityError
import logging
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_weeks import CatWeeks

from domain.repositories.catalogs.cat_weeks_repository import CatWeeksRepository
from domain.utils.constants import ErrorCode
from infrastructure.session_manager import SessionManager


logger = logging.getLogger(__name__)


@register_action("billing-collect.cat-weeks.search.in")
def get_list_all_years(payload, context):
    with SessionManager() as session_manager:

            year_repository = CatWeeksRepository(CatWeeks, session_manager)
            years = year_repository.search_years()
            return Ok(years)

    