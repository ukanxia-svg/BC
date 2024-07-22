import logging
from application.actions.custom_action import register_action
from domain.entities.filter import FilterBilling
from domain.repositories.not_air_sales.not_air_sales import NotAirSalesRepository
from domain.utils.replace_to_str import replace_to_str
from result import Ok

from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("billing-collect.not-air-sales.get.in")
def get_not_air_sales(data, context):
    with SessionManager() as session_manager:
        not_air_sales_repository = NotAirSalesRepository(session_manager)
        
        results = not_air_sales_repository.sales_get(FilterBilling(**data))
        formatted_results = [
            replace_to_str(
                {column: getattr(result, column) for column in result._fields}
            )
            for result in results
        ]
    
        return Ok(formatted_results)