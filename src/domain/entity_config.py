from domain.entities.catalogs.cat_documents_type import CatDocumentsType
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.catalogs import Catalogs
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_sansa_airplanes import CatSansaAirplanes
from domain.entities.catalogs.cat_sansa_destinities import CatSansaDestinities
from domain.entities.catalogs.cat_sansa_passengers import CatSansaPassengers
from domain.entities.catalogs.cat_sansa_tripulations import CatSansaTripulations
from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.entities.invoice.flight_plan import FlightPlan
from domain.entities.catalogs.cat_invoice_operation_class import (
    CatInvoiceOperationClass,
)
from domain.repositories.catalogs.cat_documents_type import CatDocumentsTypeRepository

from domain.repositories.catalogs.cat_invoice_subcategories_repository import (
    CatInvoiceSubTypesRepository,
)
from domain.repositories.catalogs.cat_invoicing_types_respository import (
    CatInvoiceTypesRepository,
)
from domain.repositories.catalogs.cat_moneda_sat_repository import (
    CatMonedaSatRepository,
)
from domain.repositories.catalogs.cat_formapago_sat_repository import (
    CatFormapagoSatRepository,
)


MODEL_MAP = {
    "CatInvoicingTypes": CatInvoicingTypes,
    "CatBankingInstitutions": CatBankingInstitution,
    "Catalogs": Catalogs,
    "ObjectStatus": ObjectStatus,
    "CatInvoiceSubTypes": CatInvoiceSubTypes,
    "CatInvoiceOperationClass": CatInvoiceOperationClass,
    "CatDocumentsType": CatDocumentsType,
    "CatMonedaSat": CatMonedaSat,
    "CatMetodoPagoSat": CatMetodoPagoSat,
    "CatFormaPagoSat": CatFormaPagoSat,
    "CatSansaTripulations": CatSansaTripulations,
    "CatSansaRates":CatSansaRates,
    "CatSansaAirplanes": CatSansaAirplanes,
    "CatSansaDestinities": CatSansaDestinities,
    "CatSansaPassengers": CatSansaPassengers,
    "FlightPlan":FlightPlan,
}

REPOSITORY_MAP = {
    "CatInvoicingTypesRepository": CatInvoiceTypesRepository,
    "CatInvoiceSubTypesRepository": CatInvoiceSubTypesRepository,
    "CatDocumentsTypeRepository": CatDocumentsTypeRepository,
    "CatMonedaSatRepository": CatMonedaSatRepository,
    "CatFormapagoSatRepository": CatFormapagoSatRepository,
}
