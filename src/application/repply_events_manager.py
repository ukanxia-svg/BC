from application.actions.replies import company_repply
from application.actions.replies import business_areas_reply, company_repply, subsidiaries_reply


REPPLY_ACTIONS = {
    "system.company.created": company_repply.CompanyCreateOperation.as_event,
    "system.company.updated": company_repply.CompanyUpdateOperation.as_event,
    "system.subsidiary.created": subsidiaries_reply.SubsidiaryCreateOperation.as_event,
    "system.subsidiary.updated": subsidiaries_reply.SubsidiaryUpdateOperation.as_event,

    "system.business-areas-types.created": business_areas_reply.CatBusinessAreaTypeCreateOperation.as_event,
    "system.business-areas-types.updated": business_areas_reply.CatBusinessAreaTypeUpdateOperation.as_event,
    "system.business-areas.created": business_areas_reply.BusinessAreasCreateOperation.as_event,
    "system.business-areas.updated": business_areas_reply.BusinessAreasUpdateOperation.as_event,
    "system.business-areas-products.created": business_areas_reply.BusinessAreasProductsCreateOperation.as_event,
    "system.business-areas-products.updated": business_areas_reply.BusinessAreasProductsUpdateOperation.as_event,
    "system.subsidiary-companies.created": company_repply.SubsidiaryCompaniesCreateOperation.as_event,
    "system.subsidiary-companies.updated": company_repply.SubsidiaryCompaniesUpdateOperation.as_event,
    "system.subsidiary-company-business.created": company_repply.SubsidiaryCompanyBusinessCreateOperation.as_event,
    "system.subsidiary-company-business.updated": company_repply.SubsidiaryCompanyBusinessUpdateOperation.as_event   
}

ACTIONS = {
    **REPPLY_ACTIONS,
}
