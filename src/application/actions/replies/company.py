import pendulum
from result import Err, Ok
from sqlalchemy import select, update
from application.actions.custom_action import register_action
from domain.entities.catalogs.subsidiary_companies import *
from domain.entities.companies.company import Company, CompanyNames, CompanyNamesRegimen
from domain.entities.filter import CompanyNamesRegimenFilter
from domain.repositories.business_areas.business_areas_repository import BusinessAreasRepository
from domain.repositories.companies.company import CompanyRepository
from domain.utils.constants import TZ
from domain.utils.consults import get_object_status_id
from domain.utils.enums import ObjectEnum, CatEnum

from infrastructure.session_manager import SessionManager

@register_action("system.company.created")
def create_company(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            company = information
            data_company = Company(**company)
            data_company.created_by = user
            data_company.created_at = pendulum.now(tz=TZ)
            repository = CompanyRepository(Company, session_manager)
            repository.company_add(data_company)                      
            return Ok("Company created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")
    
@register_action("system.company.updated")
def update_company(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            company = information
            data_company = Company(**company)
            data_company.updated_by = user
            data_company.updated_at = pendulum.now(tz=TZ)
            repository = CompanyRepository(Company, session_manager)
            repository.company_update(data_company)                      
            return Ok("Company updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.subsidiary-companies.created")
def create_subsidiary_company(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information
            data_entity = SubsidiaryCompaniesFilter(**data)
            repository = CompanyRepository(SubsidiaryCompanies, session_manager)

            for subsidiary_company in data_entity.subsidiary_companies_ids:
                data_subsidiary_company = SubsidiaryCompanies()
                data_subsidiary_company.subsidiary_company_id = subsidiary_company.subsidiary_company_id
                data_subsidiary_company.subsidiary_id = data_entity.subsidiary_companies.subsidiary_id
                data_subsidiary_company.company_id = subsidiary_company.company_id
                data_subsidiary_company.object_status_id = data_entity.subsidiary_companies.object_status_id
                data_subsidiary_company.society = data_entity.subsidiary_companies.society
                data_subsidiary_company.created_by = user
                data_subsidiary_company.created_at=pendulum.now(tz=TZ)
                repository.subsidiary_company_add(data_subsidiary_company)

            return Ok("subsidiary_company created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.subsidiary-companies.updated")
def update_subsidiary_company(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data_entity = information
            data_subsidiary_company = SubsidiaryCompanies(**data_entity)
            repository = CompanyRepository(SubsidiaryCompanies, session_manager)

            data_subsidiary_company.updated_by = user
            data_subsidiary_company.updated_at= pendulum.now(tz=TZ)
            repository.subsidiary_company_update(data_subsidiary_company)

            return Ok("subsidiary_company updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.subsidiary-company-business.created")
def create_subsidiary_company_business(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information
            data_entity = SubsidiaryCompanyBusinessFiler(**data)
            repository = CompanyRepository(SubsidiaryCompanyBusiness, session_manager)

            for subsidiary_company_business in data_entity.subsidiary_company_business_ids:
                data_subsidiary_company_business = SubsidiaryCompanyBusiness()
                data_subsidiary_company_business.subsidiary_company_business_id = subsidiary_company_business.subsidiary_company_business_id
                data_subsidiary_company_business.subsidiary_company_id = data_entity.subsidiary_company_business.subsidiary_company_id
                data_subsidiary_company_business.business_area_id = subsidiary_company_business.business_area_id
                data_subsidiary_company_business.object_status_id = data_entity.subsidiary_company_business.object_status_id

                data_subsidiary_company_business.created_by = user
                data_subsidiary_company_business.created_at=pendulum.now(tz=TZ)
                repository.subsidiary_company_business_add(data_subsidiary_company_business)

            return Ok("subsidiary_company_business created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.subsidiary-company-business.updated")
def update_subsidiary_company_business(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data_entity = information
            data_subsidiary_company_business = SubsidiaryCompanyBusiness(**data_entity)
            repository = CompanyRepository(SubsidiaryCompanies, session_manager)

            data_subsidiary_company_business.updated_by = user
            data_subsidiary_company_business.updated_at= pendulum.now(tz=TZ)
            repository.subsidiary_company_business_update(data_subsidiary_company_business)

            return Ok("subsidiary_company_business updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.company-names-with-regimen.created")
def create_company_name_regimen(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information

            data_entity = CompanyNamesRegimenFilter(**data)
            company_name = data_entity.company_name

            company_repository = CompanyRepository(CompanyNames, session_manager)
            company_name.created_by = user
            company_name.created_at = pendulum.now(tz=TZ)

            company_repository.company_names_add(company_name)

            company_name_regimen = data_entity.company_name_regimen

            for company_name_regimen in company_name_regimen:
   
                company_name_regimen.company_name_id = company_name.company_name_id
                company_name_regimen.created_by = user
                company_name_regimen.created_at = pendulum.now(tz=TZ)

                company_repository.company_names_add(company_name_regimen)

            return Ok("Company_Names_With_Regimen created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.company-names-with-regimen.updated")
def create_company_name_regimen(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information
            
            data_entity = CompanyNamesRegimenFilter(**data)
            company_name_id = data_entity.company_name.company_name_id
            data_entity.company_name.updated_by = user

            company_repository = CompanyRepository(CompanyNames, session_manager)
            company_repository.company_names_update(data_entity.company_name)
            company_names_regimen = company_repository.list(
                select(CompanyNamesRegimen).where(CompanyNamesRegimen.company_name_id == company_name_id)
            )
            for company_names_regimen_list in company_names_regimen: company_names_regimen_list
            company_name_id_list = list(map(lambda x: str(x.company_name_regimen_id), company_names_regimen_list))
            data_company_name_regimen_id_list = list(map(lambda x: str(x.company_name_regimen_id), data_entity.company_name_regimen))
            update_list = list(filter(lambda x: x.company_name_regimen_id in company_name_id_list, data_entity.company_name_regimen))
            create_list = list(filter(lambda x: x.company_name_regimen_id not in company_name_id_list, data_entity.company_name_regimen))
            delete_list = list(filter(lambda x: x not in data_company_name_regimen_id_list, company_name_id_list))
            object_status_id_act = get_object_status_id(ObjectEnum.CAT.value, CatEnum.ACT.value, company_repository)
            object_status_id_des = get_object_status_id(ObjectEnum.CAT.value, CatEnum.INC.value, company_repository)
            for company_name_regimen in update_list:
                company_repository.query(
                    update(CompanyNamesRegimen)
                    .where(CompanyNamesRegimen.company_name_id == company_name_id,
                        CompanyNamesRegimen.cat_regimenfiscal_sat_id == company_name_regimen.cat_regimenfiscal_sat_id)
                    .values(
                        updated_by = user,
                        updated_at = pendulum.now(tz=TZ),
                        object_status_id = object_status_id_act
                    )
                )
            for company_name_regimen in create_list:
                company_name_regimen.company_name_id = company_name_id
                company_name_regimen.created_by = user
                company_name_regimen.object_status_id = object_status_id_act
                company_repository.insert(company_name_regimen)

            for company_name_regimen in delete_list:
                company_repository.query(
                    update(CompanyNamesRegimen)
                    .where(CompanyNamesRegimen.company_name_id == company_name_id,
                        CompanyNamesRegimen.company_name_regimen_id == company_name_regimen)
                    .values(
                        updated_by = user,
                        updated_at = pendulum.now(tz=TZ),
                        object_status_id = object_status_id_des
                    )
                )           

            return Ok("Company_Names_With_Regimen updated successfully")

            #data_entity = CompanyNamesRegimenFilter(**data)
            #company_name = data_entity.company_name
            # company_repository = CompanyRepository(CompanyNames, session_manager)
            # company_name.created_by = user
            # company_name.created_at = pendulum.now(tz=TZ)

            # company_repository.company_names_update(company_name)

            # company_name_regimen = data_entity.company_name_regimen

            # for row_company_name_regimen in company_name_regimen:
            #     model_company_name_regimen = CompanyNamesRegimen()
            #     model_company_name_regimen.company_name_regimen_id = row_company_name_regimen.company_name_regimen_id
            #     model_company_name_regimen.company_name_id = row_company_name_regimen.company_name_id
            #     model_company_name_regimen.cat_regimenfiscal_sat_id = row_company_name_regimen.cat_regimenfiscal_sat_id
            #     model_company_name_regimen.object_status_id = row_company_name_regimen.object_status_id
            #     model_company_name_regimen.updated_by = user
            #     model_company_name_regimen.updated_at = pendulum.now(tz=TZ)

            #     company_repository.company_names_regimen_update(model_company_name_regimen)            

            #return Ok("Company_Names updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")
