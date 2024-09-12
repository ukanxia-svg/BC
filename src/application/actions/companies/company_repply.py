from ds_models.operations_handler.generic import CreateOperation, UpdateOperation
from domain.entities.companies.company import Company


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
