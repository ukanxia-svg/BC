import pendulum
from result import Ok, Err
from domain.utils.constants import TZ
from domain.entities.companies.company import Company
from domain.entities.filter import FilterCompaniSubsidiaryProducts
from infrastructure.session_manager import SessionManager
from domain.repositories.companies.company import CompanyRepository
from domain.utils.replace_to_str import replace_to_str
from application.actions.custom_action import register_action


@register_action("billing-collect.product.search.in")
def get_product_list(_filtersbilling, context):
    filters = FilterCompaniSubsidiaryProducts(**_filtersbilling)
    with SessionManager() as session_manager:
        company_repo = CompanyRepository(session_manager)
        search_results = company_repo.company_product_subsidiary(
            company_id=filters.company_id, subsidiary_id=filters.subsidiary_id
        )
        formatted_results = [replace_to_str(company) for company in search_results]

        return Ok(formatted_results)


@register_action("billing-collect.search-company.in")
def get_search_company(_filtersbilling, context):
    filters = FilterCompaniSubsidiaryProducts(**_filtersbilling)
    with SessionManager() as session_manager:
        company_repo = CompanyRepository(session_manager)
        search_results = company_repo.search_companies(
            search_companies=filters.search_companies
        )
        formatted_results = [replace_to_str(company) for company in search_results]
        return Ok(formatted_results)


@register_action("billing-collect.company.list.in")
def get_company_list(data, context):
    try:
        company_data = data.get("companies", None)
        with SessionManager() as session_manager:
            company_repo = CompanyRepository(session_manager)
            companies = company_repo.list_all_companies(
                company_data=company_data if company_data else None
            )
            formatted_results = [
                {
                    "company_id": str(company.company_id),
                    "name": company.name,
                    "short_name": company.short_name,
                    "long_name": company.long_name,
                    "object_status_id": str(company.object_status_id),
                    "society": company.society,
                    "zip_code": company.zip_code,
                    "issuing_company_id": company.issuing_company_id,
                    "ri": company.ri,
                    "cat_regimenfiscal_sat_id": str(company.cat_regimenfiscal_sat_id),
                    "regimenfiscal_sat": company.regimenfiscal_sat,
                    "regimenfiscal_short_name": company.regimenfiscal_short_name,
                    "regimenfiscal_name": company.regimenfiscal_name,
                    "regimenfiscal_long_name": company.regimenfiscal_long_name,
                    "regimen_object_status_id": str(company.regimen_object_status_id),
                }
                for company in companies
            ]
            return Ok(formatted_results)
    except Exception as e:
        # Aquí se captura y se registra cualquier error específico
        return Err(f"Unexpected error: {str(e)}")
