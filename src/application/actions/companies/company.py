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
    
@register_action("system.company.created")
def create_company(information, context):
    print("---> create_company")
    try:
        with SessionManager() as session_manager:
            usuario = context["email"]
            company = information["company"]
            data_company = Company(**company)
            data_company.created_by = usuario
            data_company.created_at = pendulum.now(tz=TZ)
            repository = CompanyRepository(Company, session_manager)
            repository.company_add(data_company)

            company_products = information["company_products"]
            company_id = company["company_id"]
            company_product_repo = CompanyRepository(CompanyProducts, session_manager)
            for company_product in company_products:
                data_company_product = CompanyProducts(**company_product)
                data_company_product.company_id = company_id
                data_company_product.product_id = company_product["product_id"]
                company_product_repo.company_product_add(data_company_product)

            return Ok("Company created successfully")
    except Exception as e:
        return Err(f"Error: {str(e)}")
    
@register_action("system.company.updated")
def update_company(information, context):
    print("---> update_company")
    try:
        with SessionManager() as session_manager:
            usuario = context["email"]
            company = information["company"]
            data_company = Company(**company)
            data_company.created_by = usuario
            data_company.created_at = pendulum.now(tz=TZ)
            repository = CompanyRepository(Company, session_manager)
            repository.company_add(data_company)

            company_products = information["company_products"]
            company_id = company["company_id"]
            company_product_repo = CompanyRepository(CompanyProducts, session_manager)
            # probablmente haya que eliminar y volver a crear las relaciones
            for company_product in company_products:
                data_company_product = CompanyProducts(**company_product)
                data_company_product.company_id = company_id
                data_company_product.product_id = company_product["product_id"]
                company_product_repo.company_product_add(data_company_product)

            return Ok("Company updated successfully")
    except Exception as e:
        return Err(f"Error: {str(e)}")
