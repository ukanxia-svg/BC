from ds_models.operations_handler.generic import CreateOperation, UpdateOperation
from pendulum import now
from domain.entities.companies.company import Company
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanies, SubsidiaryCompanyBusiness, SubsidiaryCompanyWithBusiness, SubsidiaryWithCompanies
from domain.utils.constants import TZ

class CompanyCreateOperation(CreateOperation):
    entity_class = Company


class CompanyUpdateOperation(UpdateOperation):
    entity_class = Company
    fields = (
        "name",
        "short_name",
        "long_name",
        "object_status_id",
        "group_id",
        "society",
        "zip_code",
        "issuing_company_id",
        "ri",
        "cat_business_line_id",

    )

class SubsidiaryCreateOperation(CreateOperation):
    entity_class = Subsidiaries

class SubsidiaryUpdateOperation(UpdateOperation):
    entity_class = Subsidiaries
    fields = (
        "name",
        "short_name",
        "long_name",
        "object_status_id",
        "subsidiary_type_id",
        "zip_code",
        "const_centre",
        "cat_country_id",
        "cat_state_id",
    )

class SubsidiaryCompaniesCreateOperation(CreateOperation):
    def get_repository_function_result(self, data, context):
        repository = self.repository_manager_class
        class_data = SubsidiaryWithCompanies(**data)

        for subsidiary_company in class_data.subsidiary_companies_ids:
            _SubsidiaryCompanies = SubsidiaryCompanies()
            _SubsidiaryCompanies.subsidiary_company_id = subsidiary_company.subsidiary_company_id
            _SubsidiaryCompanies.subsidiary_id = class_data.subsidiary_companies.subsidiary_id
            _SubsidiaryCompanies.company_id = str(subsidiary_company.company_id)
            _SubsidiaryCompanies.object_status_id = str(class_data.subsidiary_companies.object_status_id)
            _SubsidiaryCompanies.society = class_data.subsidiary_companies.society
            _SubsidiaryCompanies.created_by=context.email
            _SubsidiaryCompanies.created_at=now(tz=TZ)
            repository.insert(_SubsidiaryCompanies)
        return data


class SubsidiaryCompaniesUpdateOperation(UpdateOperation):
    entity_class = SubsidiaryCompanies
    fields = ("subsidiary_id", "company_id", "society", "updated_at", "updated_by", "object_status_id")


class SubsidiaryCompanyBusinessCreateOperation(CreateOperation):
    def get_repository_function_result(self, data, context):
        repository = self.repository_manager_class
        class_data = SubsidiaryCompanyWithBusiness(**data)

        for subsidiary_company_business in class_data.subsidiary_company_business_ids:
            _SubsidiaryCompanyBusiness = SubsidiaryCompanyBusiness()
            _SubsidiaryCompanyBusiness.subsidiary_company_business_id = subsidiary_company_business.subsidiary_company_business_id
            _SubsidiaryCompanyBusiness.subsidiary_company_id = class_data.subsidiary_company_business.subsidiary_company_id
            _SubsidiaryCompanyBusiness.object_status_id = class_data.subsidiary_company_business.object_status_id
            _SubsidiaryCompanyBusiness.business_area_id = str(subsidiary_company_business.business_area_id)
            _SubsidiaryCompanyBusiness.created_by=context.email
            _SubsidiaryCompanyBusiness.created_at=now(tz=TZ)
            repository.insert(_SubsidiaryCompanyBusiness)
        return data


class SubsidiaryCompanyBusinessUpdateOperation(UpdateOperation):
    entity_class = SubsidiaryCompanyBusiness
    fields = (
        "subsidiary_company_id",
        "business_area_id",
        "object_status_id",
        "updated_at",
        "updated_by",
    )