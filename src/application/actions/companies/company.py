import pendulum
from result import Ok
from domain.utils.constants import TZ
from domain.entities.companies.company import Company
from domain.entities.filter import FilterCompaniSubsidiaryProducts
from infrastructure.session_manager import SessionManager
from domain.repositories.companies.company import CompaniRepository
from domain.utils.replace_to_str import replace_to_str
from application.actions.custom_action import register_action

@register_action("billing-collect-product-search-in")
def get_product_list(_filtersbilling, context):
    filters = FilterCompaniSubsidiaryProducts(**_filtersbilling)
    with SessionManager() as session_manager:
        company_repo = CompaniRepository(session_manager)
        search_results = company_repo.company_product_subsidiary(
            company_id = filters.company_id,
            subsidiary_id = filters.subsidiary_id
        )
        formatted_results = [replace_to_str(company) for company in search_results]

        return Ok(formatted_results)