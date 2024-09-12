from application.actions.companies import company_repply
from application.actions.companies import subsidiary_repply 

REPPLY_ACTIONS = {
    "system.company.created": company_repply.CompanyCreateOperation.as_event,
    "system.company.updated": company_repply.CompanyUpdateOperation.as_event,
    "system.subsidiary.created": subsidiary_repply.SubsidiaryCreateOperation.as_event,
    "system.subsidiary.updated": subsidiary_repply.SubsidiaryUpdateOperation.as_event,
}

ACTIONS = {
    **REPPLY_ACTIONS,
}
