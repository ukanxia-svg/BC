from domain.entities.catalogs.cat_catalogo_paises_sat import CatCatalogoPaisesSat
from domain.entities.catalogs.cat_documents_type import CatDocumentsType
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.catalogs.cat_meses_sat import CatMesesSat
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_periodicidad_sat import CatPeriodicidadSat
from domain.entities.catalogs.cat_sansa_airplanes import CatSansaAirplanes
from domain.entities.catalogs.cat_sansa_destinities import CatSansaDestinities
from domain.entities.catalogs.cat_sansa_passengers import CatSansaPassengers
from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.entities.catalogs.cat_sansa_tripulations import CatSansaTripulations
from domain.entities.catalogs.cat_type_tax import CatTypeTax
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.entities.catalogs.catalogs import Catalogs
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoice_operation_class import (
    CatInvoiceOperationClass,
)

from domain.repositories.catalogs.cat_invoice_subcategories_repository import (
    CatInvoiceSubTypesRepository,
)
from domain.repositories.catalogs.cat_sansa_airplanes_repository import (
    CatSansaAirplanesRepository,
)
from domain.repositories.catalogs.cat_sansa_rates_repository import (
    CatSansaRatesRepository,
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
    "CatCatalogoPaisesSat": CatCatalogoPaisesSat,
    "CatTypeTax": CatTypeTax,
    "CatPeriodicidadSat": CatPeriodicidadSat,
    "CatUsocfdiSat": CatUsocfdiSat,
    "CatMesesSat": CatMesesSat,
    "CatSansaPassengers": CatSansaPassengers,
    "CatSansaRates": CatSansaRates,
    "CatSansaAirplanes": CatSansaAirplanes,
    "CatSansaDestinities": CatSansaDestinities,
    "CatSansaTripulations": CatSansaTripulations,
}

REPOSITORY_MAP = {
    "CatInvoiceSubTypes": CatInvoiceSubTypesRepository,
    "CatSansaRates": CatSansaRatesRepository,
    "CatSansaAirplanes": CatSansaAirplanesRepository,
}
