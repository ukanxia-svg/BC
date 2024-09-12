import logging
import pendulum
from sqlalchemy.exc import IntegrityError
from result import Ok, Err
from domain.entities.companies.company import Company
from domain.entities.companies.company_products import CompanyProducts
from domain.utils.constants import TZ, ErrorCode

from domain.entities.filter import FilterCompaniSubsidiaryProducts, FilterCompanySeries
from infrastructure.session_manager import SessionManager
from domain.repositories.companies.company import CompanyRepository
from domain.utils.replace_to_str import replace_to_str
from application.actions.custom_action import register_action
from infrastructure.session_transaction import session_transaction
from ds_models.operations_handler.generic import CreateOperation, UpdateOperation


logger = logging.getLogger(__name__)

@register_action("billing-collect.product.search.in")
def get_product_list(_filtersbilling, context):
    filters = FilterCompaniSubsidiaryProducts(**_filtersbilling)
    with SessionManager() as session_manager:
        company_repo = CompanyRepository(Company, session_manager)
        search_results = company_repo.company_product_subsidiary(
            company_id=filters.company_id, subsidiary_id=filters.subsidiary_id
        )
        formatted_results = [replace_to_str(company) for company in search_results]

        return Ok(formatted_results)

@register_action("billing-collect.company.search.in")
def get_search_company(_filtersCompany, context):
    try:
        with SessionManager() as session_manager:
            filters = FilterCompanySeries(**_filtersCompany)
            company_repo = CompanyRepository(Company, session_manager)
        return Ok(company_repo.list_company_with_search(filters))
    except IntegrityError as e:
        logger.error( f"Error de integridad de datos: {e}", stack_info=True, exc_info=True)
        return Err(ErrorCode.ERROR_INTEGRITY.value)


@register_action("billing-collect.company.list.in")
def get_company_list(data, context):
    try:
        company_data = data.get("companies", None)
        cat_document_type_id = data.get("cat_document_type_id")
        is_electronic = data.get("is_electronic")
        object_status_id = data.get("object_status_id")
        company_id = data.get("company_id", None)

        if not cat_document_type_id:
            return Err("cat_document_type_id is required")

        with SessionManager() as session_manager:
            company_repo = CompanyRepository(Company, session_manager)
            companies = company_repo.list_companies_with_series_filters(
                company_data=company_data,
                cat_document_type_id=cat_document_type_id,
                is_electronic=is_electronic,
                object_status_id=object_status_id,
                company_id=company_id
            )
            return Ok(companies)
    except ValueError as e:
        return Err(str(e))
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
    
@register_action("billing-collect.cat-series.search.in")
def get_series_by_company(_filtersCompany, context):
    try:
        
        with SessionManager() as session_manager:
            filters = FilterCompanySeries(**_filtersCompany)
            company_repo = CompanyRepository(Company, session_manager)
        return Ok(company_repo.list_company_with_search(filters))
    except IntegrityError as e:
        logger.error( f"Error de integridad de datos: {e}", stack_info=True, exc_info=True)
        return Err(ErrorCode.ERROR_INTEGRITY.value)
    
@register_action("billing-collect.company_subsidiary_id.search.in")
def get_subsidiary_id(data, context):
    try:
        with SessionManager() as session_manager:
            company_repository = CompanyRepository(Company, session_manager)

            return Ok(company_repository.get_company_issuing_company_id(data["company_id"]))
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
