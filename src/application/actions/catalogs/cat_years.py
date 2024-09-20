

from result import Err, Ok
from sqlalchemy.exc import IntegrityError
import logging
from application.actions.custom_action import register_action
from domain.entities.catalogs.cat_years import CatYears
# from domain.entities.catalogs.cat_years import CatWeeks

from domain.repositories.catalogs.cat_years_repository import CatYearsRepository
from domain.utils.constants import ErrorCode
from infrastructure.session_manager import SessionManager


logger = logging.getLogger(__name__)

    
@register_action("billing-collect.cat-weeks.search.in")
def get_list_all_years(payload, context):
    with SessionManager() as session_manager:

            year_repository = CatYearsRepository(CatYears, session_manager)
            years = year_repository.search_years()
            return Ok(years)

    