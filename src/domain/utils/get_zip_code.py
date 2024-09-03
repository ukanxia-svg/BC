from domain.utils.business_constants import Business_constants
from domain.utils.constants import Subsidiaries, CatCompanies
from domain.repositories.companies.subsidiary import SubsidiariesRepository

def get_zipcode(subsidiaries,rfc, comapany_id, subsidiary_id, 
                zip_code, cp):
    if rfc != Business_constants.RFC_GENERAL_PUBLIC:
        return cp
    if comapany_id == CatCompanies.TVA.value: 
            if subsidiary_id == Subsidiaries.NACIONAL.value:
                return zip_code 
            subsidiary_zip_code = SubsidiariesRepository.get_subsidiary_zip_code(subsidiaries, subsidiary_id)
            return subsidiary_zip_code
    return zip_code