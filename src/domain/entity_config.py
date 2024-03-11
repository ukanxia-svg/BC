from enum import Enum
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.catalogs.catalogs import Catalogs
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.invoice.invoices import Invoices
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.invoice.invoice_fix_data import InvoiceFixData


from domain.repositories.catalogs.cat_invoice_subcategories_repository import (
    CatInvoiceSubTypesRepository,
)


MODEL_MAP = {
    "CatInvoicingTypes": CatInvoicingTypes,
    "CatBankingInstitutions": CatBankingInstitution,
    "Catalogs": Catalogs,
    "ObjectStatus": ObjectStatus,
    "CatInvoiceSubTypes": CatInvoiceSubTypes,
    "Invoices": Invoices,
    "InvoiceDetails" : InvoiceDetails,
    "GeneralPublic" : GeneralPublic,
    "InvoiceFixData" : InvoiceFixData
}

REPOSITORY_MAP = {"CatInvoiceSubTypesRepository": CatInvoiceSubTypesRepository}
