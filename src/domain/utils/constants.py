import os
from enum import Enum
from collections import namedtuple

Information: namedtuple = namedtuple("Information", ["data", "context"])
DB_SECRET_NAME = os.environ["DB_SECRET_NAME"]

TZ = os.environ.get("TZ", "America/Mexico_City")
MAX_ROWS = int(os.environ.get("MAX_ROWS", 50))

SCHEMA_BILLING = "BILLING-COLLECT"

class Order(Enum):
    ASC = 1
    DESC = 0

class CatDocumentTypes(Enum):
    FACTURA = "4548a43c-b672-4f57-aa57-9b61d4ae5451"
    NOTA_DE_CREDITO = "afaa13d2-48b3-4b1e-8814-4c1e8a5be552"

class ErrorCode(Enum):
    UNEXPECTED_ERROR = "unexpected_error"
    DB_COMMON_ERROR = "database_common_error"
    UNSUPPORTED_EVENT = "unsupported_event"

    INVALID_DATA = "invalid_data"
    EVENT_NOT_FOUND = "event_not_found"
    NOT_VALID_BANK = "bank_not_found"
    INTERNAL_ERROR = "internal_error"
    WITHOUT_INFORMATION = "without_information"
    ATTRIBUTE_NOT_FOUND = "attribute not found"
    NOT_VALID_CUENTA_TERCERO = "node cuenta terceros is not valid"
    NOT_VALID_INVOICE_CLASSIFICATION = "node invoice classification is not valid"
    CASE_NOT_VALID = "case is not valid"
    MISSING_ARGUMENTS = "there are missing arguments in request"

class ActionTypes(Enum):
    CREDIT_NOTES_SEARCH = "credit_notes_search"
    CFDI_RELATIONSHIP_SEARCH = "cfdi_relationship_search"
    
""" GAVV
"""
REQUIRED_PRIMARY_FIELDS= ["created_by","currency_id","customer_id","company_id","subsidiary_id", "invoices_list","payments_list"]
REQUIRED_INVOICE_FIELDS= ["invoice_id","amount_relate_invoice","tax_id"]
SIZES_PER_PAGE =[2, 50, 100, 250]
FILTERS_PAYMENT_INVOICE =["page","per_page", "date_init", "date_end"]

class Status(Enum):
    ACTIVO = "fa81c17a-8a85-4329-9b07-3612251ccfbf"
    INACTIVO = "744deee0-304c-48c7-a21d-d2a9d6623813"
    EN_TRANSITO = "219f527d-e27a-4453-bd06-8bf12fa04e39"
    CANCELADA_POR_SUSTITUCION = '2aa991da-aa95-4035-bf01-358a82480590'
    CANCELADO = 'd608e606-1a09-4a92-92d9-d31c0c3e6b40'
    ENV_CANCELACION = 'c92e7fd4-7b73-450d-a583-36ee6e7aa7dc'
    PAGADA = '4dde4c7a-5779-44f6-a92b-1258c2b28d6d'
    PAGADA_PARCIALMENTE = '6ca952f5-7472-423b-a231-c610a909cf51'
    PENDIENTE_DE_ENTREGA = 'c62fa341-b45c-425f-b023-1e89a56d6b76'
    PENDIENTE_DE_PAGO = '89a35c35-ce32-4743-8783-f4ffd24bcdd2'
    SUSTITUCION = 'f1fbf235-9687-444d-9460-c29418475509'
    ALL = 'all'
class Catalogs(Enum):
    CAT_INVOICE_TYPES = "CatInvoicingTypes"
    CAT_INVOICE_SUBCATEGORIES = "CatInvoiceSubTypes"
    CAT_DOCUMENTS_TYPE = "CatDocumentsType"
    CAT_INVOICE_OPERATION_CLASS = "CatInvoiceOperationClass"
    CAT_MONEDA_SAT = "CatMonedaSat"
    CAT_METODOPAGO_SAT = "CatMetodoPagoSat"
    CAT_FORMAPAGO_SAT = "CatFormaPagoSat"
    CAT_PERIODICIDAD_SAT = "CatPeriodicidadSat"
    CAT_TYPE_TAX = "CatTypeTax"
    CAT_TAXES = "CatTaxes"
    CAT_CATALOGO_PAISES_SAT = "CatCatalogoPaisesSat"
    CAT_USOCFDI_SAT = "CatUsocfdiSat"
    CAT_MESES_SAT = "CatMesesSat"
    CAT_SANSA_PASSENGERS = "CatSansaPassengers"
    CAT_SANSA_AIRPLANES = "CatSansaAirplanes"
    CAT_SANSA_RATES = "CatSansaRates"
    CAT_SANSA_DESTINITIES = "CatSansaDestinities"
    CAT_SANSA_TRIPULATIONS = "CatSansaTripulations"
    CAT_MOTIVOCANCELACION_SAT = "CatMotivocancelacionSat"
    CAT_PAYMENT_INVOICE = "CatPaymentInvoice"
    CAT_PRODUCTOS_SERVICIOS_SAT = "CatProductosServiciosSat"
    REGIMENFISCAL_USOCFDI_SAT = "RegimenfiscalUsocfdiSat"
    CAT_TIPORELACION_SAT = "CatTiporelacionSat"
    CAT_REGIMENFISCAL_SAT = "CatRegimenfiscalSat"
    CAT_CLAVEUNIDAD_SAT = "CatClaveunidadSat"
    CAT_BANKING_INSTITUTIONS = "CatBankingInstitution"
    CAT_PRODUCTS = "CatProductosServiciosSat"
    CAT_SERIES = "CatSeries"

REQUIRED_PAYMENT_FIELDS= ["payment_id","payment_date","amount_relate_payment","tax_id", "reference_bankfeed"]
SIZES_PER_PAGE =[5, 50, 100, 250]
FILTERS_PAYMENT_INVOICE =["page","per_page"]
INVOICE_STATUS_CREATED = "219f527d-e27a-4453-bd06-8bf12fa04e39"

class DecimalsLimits(Enum):
    LEFT_LIMIT_ALLOWED=float("-0.001")
    RIGHT_LIMIT_ALLOWED=float("0.001")
    
    LEFT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE=float("-0.5")
    RIGHT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE=float("0.5")

