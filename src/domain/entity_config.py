from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitutions
from domain.entities.catalogs.catalogs import Catalogs
from domain.entities.catalogs.object_status import ObjectStatus

# from srcdomain.repositories.repository_example import RepositoryExample
# from domain.repositories.catalogs_respository import CatalogsRepository

MODEL_MAP = {
    "CatInvoicingTypes": CatInvoicingTypes,
    "CatBankingInstitutions": CatBankingInstitutions,
    "Catalogs": Catalogs,
    "ObjectStatus": ObjectStatus,
}

REPOSITORY_MAP = {
    # 'Catalogs':CatalogsRepository
    #'CatInvoicingTypes': CatInvoicingTypes,
}
