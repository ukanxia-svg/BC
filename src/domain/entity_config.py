from domain.entities.catalogs.cat_catalogo_paises_sat import CatCatalogoPaisesSat
from domain.entities.catalogs.cat_clave_unidad_subsidiary import CatClaveunidadSubsidiary
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_documents_type import CatDocumentsType
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.catalogs.cat_meses_sat import CatMesesSat
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_motivocancelacion_sat import CatMotivocancelacionSat
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.catalogs.cat_periodicidad_sat import CatPeriodicidadSat
from domain.entities.catalogs.cat_productos_servicios_sat import (
    CatProductosServiciosSat,
)
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_regimenfiscal_usocfdi_sat import (
    RegimenfiscalUsocfdiSat,
)
from domain.entities.catalogs.cat_sansa_airplanes import CatSansaAirplanes
from domain.entities.catalogs.cat_sansa_destinities import CatSansaDestinities
from domain.entities.catalogs.cat_sansa_passengers import CatSansaPassengers
from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.entities.catalogs.cat_sansa_tripulations import CatSansaTripulations
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_tiporelacion_sat import CatTiporelacionSat
from domain.entities.catalogs.cat_type_tax import CatTypeTax
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.entities.catalogs.catalogs import Catalogs
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_sansa_airplanes import CatSansaAirplanes
from domain.entities.catalogs.cat_sansa_destinities import CatSansaDestinities
from domain.entities.catalogs.cat_sansa_passengers import CatSansaPassengers
from domain.entities.catalogs.cat_sansa_tripulations import CatSansaTripulations
from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.entities.catalogs.subsidiary_taxes import SubsidiaryTaxes
from domain.entities.invoice.flight_plan import FlightPlan
from domain.entities.catalogs.cat_invoice_operation_class import (
    CatInvoiceOperationClass,
)
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.invoice.subsidiary_invoice_types import SubsidiaryInvoiceTypes
from domain.repositories.GeneralRepository.GeneralRepository import GeneralRepository
from domain.repositories.catalogs.cat_claveunidad_sat_repository import CatClaveUnidadRepository
from domain.repositories.catalogs.cat_formapago_sat_repository import CatFormaPagoFilterRepository
from domain.repositories.catalogs.cat_invoice_subcategories_repository import (
    CatInvoiceSubTypesRepository,
)
from domain.repositories.catalogs.cat_invoicetype_repository import CatInvoiceTypeRepository
from domain.repositories.catalogs.cat_metodopago_sat_repository import CatMetodoPagoRepository
from domain.repositories.catalogs.cat_motivocancelacion_repository import CatMotivoCancelacionRepository
from domain.repositories.catalogs.cat_regimenfiscal_sat_repository import (
    CatRegimenFiscalSatRepository,
)
from domain.repositories.catalogs.cat_sansa_airplanes_repository import (
    CatSansaAirplanesRepository,
)
from domain.repositories.catalogs.cat_sansa_rates_repository import (
    CatSansaRatesRepository,
)

from domain.entities.invoice.invoices import Invoices
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.contracts.contracts_invoice import ContractsInvoice
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment
from domain.entities.credit.credit import (CreditNote, CreditNoteDetail, CreditNoteInvoice)

from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.repositories.catalogs.cat_series_repository import CatSeriesRepository
from domain.repositories.catalogs.cat_weeks_repository import CatWeeksRepository
from domain.entities.catalogs.cat_weeks import CatWeeks
from domain.repositories.invoice.invoice_repository import FilteredInvoiceRepository
from domain.repositories.Contract.filtered_contract_repository import FilteredContractRepository
from infrastructure.repositories.Cat_Invoices_outer_id.cat_invoice_outer_id import CatInvoicesOuterIdRepository
from infrastructure.repositories.Contracts.contract_repository import ContractRepository
from infrastructure.repositories.Customers.customer_repository import CustomerRepository
from infrastructure.repositories.Invoices.flat_fee_repository import FlatFeeRepository
from infrastructure.repositories.Invoices.invoice_repository import InvoiceRepository
from infrastructure.repositories.Electronic_Postmark.electronic_postmark import ElectronicPostmarkRepository
from infrastructure.repositories.other_income.other_income_repository import OtherIncomeRepository
from infrastructure.repositories.Subsidiaries.subsidiary_repository import SubsidiaryRepository
from infrastructure.repositories.Subsidiaries.subsidiary_parameters_repository import SubsidiaryParametersRepository


MODEL_MAP = {
    "CatInvoicingTypes": CatInvoicingTypes,
    "CatBankingInstitution": CatBankingInstitution,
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
    "CatSansaTripulations": CatSansaTripulations,
    "CatSansaRates": CatSansaRates,
    "CatSansaAirplanes": CatSansaAirplanes,
    "CatSansaDestinities": CatSansaDestinities,
    "CatSansaPassengers": CatSansaPassengers,
    "CatTiporelacionSat": CatTiporelacionSat,
    "RegimenfiscalUsocfdiSat": RegimenfiscalUsocfdiSat,
    "CatProductosServiciosSat": CatProductosServiciosSat,
    "CatMotivocancelacionSat": CatMotivocancelacionSat,
    "CatPaymentInvoice": CatPaymentInvoice,
    "CatTaxes": CatTaxes,
    "CatRegimenfiscalSat": CatRegimenfiscalSat,
    "FlightPlan": FlightPlan,
    "CatClaveunidadSat": CatClaveunidadSat,
    "CatSeries": CatSeries,
    "SubsidiaryInvoiceTypes": SubsidiaryInvoiceTypes,
    "CatWeeks": CatWeeks,
    "SubsidiaryTaxes": SubsidiaryTaxes,
    "CatClaveunidadSubsidiary": CatClaveunidadSubsidiary,
    "invoices":Invoices,
    "invoice_details":InvoiceDetails,
    "contracts_invoice":ContractsInvoice,
    "bank_deposit": BankDeposit,
    "payment": Payment,
    "credit_note":CreditNote,
    "credit_note_details":CreditNoteDetail,
    "credit_note_invoice":CreditNoteInvoice
}

REPOSITORY_MAP = {
    "CatInvoiceSubTypes": CatInvoiceSubTypesRepository,
    "CatSansaRates": CatSansaRatesRepository,
    "CatSansaAirplanes": CatSansaAirplanesRepository,
    "RegimenfiscalUsocfdiSat": CatRegimenFiscalSatRepository,
    "CatTaxes": CatTaxesRepository,
    "CatSeries": CatSeriesRepository,
    "CatWeeksRepository": CatWeeksRepository,
    "FilteredInvoiceRepository": FilteredInvoiceRepository,
    "FilteredContractsRepository": FilteredContractRepository,
    "Invoice": InvoiceRepository,
    "Contract": ContractRepository,
    "ElectronicPostmark": ElectronicPostmarkRepository,
    "CatInvoicesOuterId": CatInvoicesOuterIdRepository,
    "Subsidiary": SubsidiaryRepository,
    "GeneralRepository": GeneralRepository,
    "CatFormaPagoSat": CatFormaPagoFilterRepository,
    "CatMetodoPagoSat": CatMetodoPagoRepository,
    "CatClaveunidadSat": CatClaveUnidadRepository,
    "CatMotivocancelacionSat": CatMotivoCancelacionRepository,
    "CatInvoicingTypes": CatInvoiceTypeRepository,
    "FlatFee": FlatFeeRepository,
    "OtherIncome": OtherIncomeRepository,
    "Customer": CustomerRepository,
    "SubsidiaryParameters": SubsidiaryParametersRepository
}

GLOBAL_INTEGRATION_EVENTS = [
    "PaymentAsync.register-national-payment",
    "PaymentAsync.register-local-payment",
    "billing-collect.update.document.in",
    "PaymentAsync.manual-local-payment",
]

