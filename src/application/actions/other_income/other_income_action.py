import logging

from result import Ok

from application.actions.custom_action import register_action
from domain.entities.filter import FilterBilling
from infrastructure.repositories.other_income.other_income_repository import OtherIncomeRepository
from infrastructure.session_manager import SessionManager


logger = logging.getLogger(__name__)


@register_action("billing-collect.other-income.get.in")
def get_other_income(data, context):
    """
    Obtiene otros ingresos según los filtros proporcionados
    """
    with SessionManager() as session_manager:
        other_income_repository = OtherIncomeRepository(session_manager.session)
        results = other_income_repository.get_other_income(FilterBilling(**data))
        
        return Ok(results)
    