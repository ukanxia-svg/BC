from decimal import Decimal
import os
from enum import Enum, unique
from collections import namedtuple
from uuid import UUID

Information: namedtuple = namedtuple("Information", ["data", "context", "domain_events", "tools"])
DB_SECRET_NAME = os.environ["DB_SECRET_NAME"]
S3_BUCKET_CREDIT_NOTES = os.environ.get("S3_BUCKET_CREDIT_NOTES", "")
S3_BUCKET_INVOICES = os.environ.get("S3_BUCKET_INVOICES", "")
JWT_SECRET_NAME = os.environ.get("JWT_SECRET_NAME", "")

TZ = os.environ.get("TZ", "America/Mexico_City")
MAX_ROWS = int(os.environ.get("MAX_ROWS", 50))

SCHEMA_BILLING_MONGO = "BILLING-COLLECT"
SCHEMA_BILLING = "core"

SEQ_INVOICE_REQUEST = "SEQ_INVOICE_REQUEST"
SEQ_ELECTRONIC_POSTMARK = "SEQ_ELECTRONIC_POSTMARK"
PAYMENT_SUPPLEMENT_COMPLEMENT_COUNTER = "PAYMENT_SUPPLEMENT_COMPLEMENT_COUNTER"
PAYMENT_SUPPLEMENT_GROUP_COUNTER= "PAYMENT_SUPPLEMENT_GROUP_COUNTER"

DOMAIN_BILLING_UUID = '06736565-d281-7f74-8000-3db5bf2e9707'

AFECTACION_INGRESOS_SUBJECT_ID = UUID("019083fa-7f82-760d-bc10-082e16060d6d")

class FormatDate(Enum):
    RFC = "01922bd5-20ad-721c-a4ba-b4c3c0b40987"

class Order(Enum):
    ASC = 1
    DESC = 0

class FormatService(Enum):
    PARKING = ("01", "PARKING")
    EXCHANGE = ("02", "EXCHANGE")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj

class CatDocumentTypes(Enum):
    FACTURA = "019051c3-b390-7e3a-bf88-1eb4b8bd424d"
    NOTA_DE_CREDITO = "019051c3-b390-7c16-b831-b7bd3c09d360"
    PAGO = "019051c3-b390-7982-b6e0-2707a9a42fc1"
    COMPLEMENTO_DE_PAGO = "019051c3-b390-7faf-a84d-78e713820ded"

class OkCode(Enum):
    INVOICE_SUCCESS = "Invoice created successfully"
    CUSTOMER_ACTIVATED_SUCCESS = "The client has been activated successfully"
    PAYMENT_SUPPLEMENT_SENT_TO_MULTIPAC_MESSAGE = "REP: Sending payment supplement info to multipac"

class ErrorCode(Enum):
    UNEXPECTED_ERROR = "unexpected_error"
    DB_COMMON_ERROR = "database_common_error"
    UNSUPPORTED_EVENT = "unsupported_event"
    ERROR_INTEGRITY = "Data integrity error"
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
    INVOICE_CREATE_ERROR = "The invoice was not created"
    CONTRACT_BALANCE_ERROR = "unable to attach the contract"
    FINANCIAL_EXPENSE_EXCEEDS = "financial_expense_exceeds_subtotal"
    ERROR_MESSAGE_POSTMARK_STAMPED = (
        "There is an error, the eletronic document was not stamped"
    )
    INVOICE_ALREADY_USED = "La factura ya ha sido utilizada"
    NOT_SUPPORTED_DOCUMENT = "Documento no reconocido"
    MISSING_UUID_POSTMARK = 'Missing uuid_postmark attribute'
    CFDI_ALREADY_CANCELLED = "CFDI already cancelled"
    INVALID_RELATION = "El Tipo de relación de factura no existe"
    DIFFERENT_CLIENT = "Cliente de factura a relacionar no es el mismo cliente a facturar"
    SUBSIDIARY_NOT_FOUND = "El campo 'subsidiary_id' es obligatorio y no fue proporcionado o es inválido"
    ERROR_IN_DOCUMENT = "error_at_create_document"

class ActionTypes(Enum):
    CREDIT_NOTES_SEARCH = "credit_notes_search"
    CFDI_RELATIONSHIP_SEARCH = "cfdi_relationship_search"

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
    CAT_SUBSIDIARY_INVOICE_TYPES = "SubsidiaryInvoiceTypes"
    CAT_WEEKS = 'CatWeeks'

INVOICE_STATUS_CREATED = "219f527d-e27a-4453-bd06-8bf12fa04e39"

""" GAVV
"""
REQUIRED_PRIMARY_FIELDS = [
    "created_by",
    "currency_id",
    "customer_id",
    "company_id",
    "subsidiary_id",
    "invoices_list",
    "payments_list",
]
REQUIRED_INVOICE_FIELDS = [
    "payment_invoice_id",
    "invoice_id",
    "amount_relate_invoice",
    "tax_id",
]
REQUIRED_PAYMENT_FIELDS = [
    "payment_invoice_id",
    "payment_id",
    "payment_date",
    "amount_relate_payment",
    "tax_id",
    "reference_bankfeed",
]
SIZES_PER_PAGE = [10, 50, 100, 200]
FILTERS_PAYMENT_INVOICE = ["page", "per_page"]

class DecimalsLimits(Enum):

    LEFT_LIMIT_ALLOWED = Decimal("-0.5")
    RIGHT_LIMIT_ALLOWED = Decimal("0.5")

    LEFT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE = Decimal("-0.5")
    RIGHT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE = Decimal("0.5")

    NUMBER_FOR_RETENTION = Decimal("0.05")

class CatTypeTaxes(Enum):
    IEPS_TAX_ID = "018fa26e-64d4-724c-b82a-364ff6ec3ee2"
    IVA_RETENIDO_TAX_ID = "018ef8ab-ad43-7d2c-a3a7-860a065c77d2"
    IVA_TAX_ID = "018ef8ab-ad43-77a9-8b3d-d9c4536e50f9"

@unique
class Subsidiaries(Enum):
    NACIONAL = ("019055d0-7a3c-7972-87f3-b52706b4fc67", "NACIONAL")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj

WITHOUT_FOLIO = "S/F"

WITHOUT_CONTRACT = "S/C"

@unique
class CatConversionType(Enum):
    SIN_CAMBIOS = "0190604c-2521-7b4a-b634-e054b004692c"


class CatCompanies(Enum):
    TVA = "01905be7-37c3-780e-b795-084690bfd8c3"

@unique
class CatRegimenfiscalSat(Enum):
    INCORPORACIÓN_FISCAL = ("019051fc-8697-7712-8f59-809d1b82ea28", "INCORPORACIÓN_FISCAL")
    SIN_OBLIGACIONES_FISCALES = ("019051fc-8697-7993-9742-ab55a7a4093e", "SIN_OBLIGACIONES_FISCALES")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj
    
@unique
class OperationType(Enum):
    ALTA = "ALTA"
    BAJA = "BAJA"

SOCIETY_DEFAULT = '500'

NOTIFICATION_PROMISSORY = 'application_promissory_notes'
NOTIFICATION_PROMISSORY_CREATE = 'invoice_promissory_notes_create'
NOTIFICATION_PROMISSORY_UPDATE = 'invoice_promissory_notes_update'
NOTIFICATION_PROMISSORY_DELETE = 'invoice_promissory_notes_delete'

class CatTipoRelacionSat(Enum):
    REPLACE_CFDI_04 = "0190557a-b5f7-79d8-a460-ecde95c9bd76"
    NC_DE_DOC_RELACIONADOS_01 = "0190557a-b5f7-71cb-ad6b-35811c1e6678"

@unique
class Subjects(Enum):
    AFECTACION_DE_INGRESOS = ("019083fa-7f82-760d-bc10-082e16060d6d", "AFECTACION_DE_INGRESOS")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj
    NC_DE_DOC_RELACIONADOS_01 = "0190557a-b5f7-71cb-ad6b-35811c1e6678"
    NC_DE_DOC_RELACIONADOS_01 = "0190557a-b5f7-71cb-ad6b-35811c1e6678"
    
class RangeTolerance(Enum):
    MIN_AMOUNT_TOLERANCE = Decimal("1.00")
    MAX_AMOUNT_TOLERANCE = Decimal("10000.00")
    NC_DE_DOC_RELACIONADOS_01 = "0190557a-b5f7-71cb-ad6b-35811c1e6678"

@unique
class Subjects(Enum):
    AFECTACION_DE_INGRESOS = ("019083fa-7f82-760d-bc10-082e16060d6d", "AFECTACION_DE_INGRESOS")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj

class RetainedType(Enum):
    MILLAR = "MILLAR"
    PORCENTAJE = "PORCENTAJE"

class Features(Enum):
    FEATURE_FLAG_KEY = "use_refactored_invoice_flow"
    FEATURE_FLAG_CREATE_PAYMENT_SUPPLEMENT = "use_create_payment_supplement"
    FEATURE_FLAG_BATCH_KEY = "use_builder_invoice_batch"
    FEATURE_FLAG_NEW_SERVICE = "use_new_service_invoice"
    FEATURE_VARIABLE_CUSTOMER = "use_variables_customer"
    
class TaxFlow(Enum):
    """Flujo del impuesto: se transfiere al cliente o se retiene."""
    TRANSFERRED = "Trasladado"
    WITHHELD    = "Retenido"

class FactorType(Enum):
    """Tipo de factor según catálogo c_TipoFactor del SAT."""
    RATE    = "Tasa"
    QUOTA   = "Cuota"
    EXEMPT  = "Exento"


OPERATIONS = {
    ">": "$gt",
    "<": "$lt",
    ">=": "$gte",
    "<=": "$lte",
    "=": "$eq",
    "!=": "$ne"
}

PAGINATIONS_FIELDS = {
    "asc":1,
    "desc": -1
}


class OperationType(Enum):
    """Tipos de operaciones para el manejo de documentos."""
    ALTA = "ALTA"
    BAJA = "BAJA"
    REVIVIR = "REVIVIR"


class CatTaxesIds(Enum):
    IVA0 = ("01905718-6b15-769a-8675-18b8d69e1d86", "IVA0")
    IVA8 = ("01905718-6b15-767f-8ca2-4ee38724100c", "IVA8")
    IVA16 = ("01905718-6b15-7b8f-a5c1-97aebdcec55a", "IVA16")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj

class CatMetodoPagoSatIds(Enum):
    PIP = ("0190602d-88a2-715b-a7d7-60461bc5eb36", "PIP")
    PUE = ("0190602d-88a2-7c03-b81f-3cd79c6b84e2", "PUE")
    PPD = ("0190602d-88a2-7811-b1a2-8001105c6e92", "PPD")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj
    
REGIMENES_PERSONA_MORAL = {
    "601": "General de Ley Personas Morales",
    "603": "Personas Morales con Fines no Lucrativos",
    "607": "Régimen de Enajenación o Adquisición de Bienes",
    "610": "Residentes en el Extranjero sin Establecimiento Permanente en México",
    "620": "Sociedades Cooperativas de Producción que optan por diferir sus ingresos",
    "622": "Actividades Agrícolas, Ganaderas, Silvícolas y Pesqueras (Personas Morales)",
    "623": "Opcional para Grupos de Sociedades",
    "624": "Coordinados",
}

REGIMENES_PERSONA_FISICA = {
    "605": "Sueldos y Salarios e Ingresos Asimilados a Salarios",
    "606": "Arrendamiento",
    "607": "Régimen de Enajenación o Adquisición de Bienes",
    "608": "Demás ingresos",
    "611": "Ingresos por Dividendos (Socios y Accionistas)",
    "612": "Personas Físicas con Actividades Empresariales y Profesionales",
    "614": "Ingresos por intereses",
    "615": "Régimen de los ingresos por obtención de premios",
    "616": "Sin obligaciones fiscales (público en general)",
    "621": "Incorporación Fiscal",
    "622": "Actividades Agrícolas, Ganaderas, Silvícolas y Pesqueras (Personas Físicas)",
}

APPLICATION_PAYMENT_OUT = "billing-collect.relationship-payment-invoice.created.out"
EVENT_INVOICE_BATCH = "billing-collect.invoices-batch.create.in"

class FormatStrings(Enum):
    PAYMENT_SUPPLEMENT_DATE_FILTER_SYNTAX = "%Y-%m-%dT%H:%M:%S.%fZ"
    NC_DE_DOC_RELACIONADOS_01 = "0190557a-b5f7-71cb-ad6b-35811c1e6678"

class Events(Enum):
    """Event IN"""

    """Event OUT"""
    TRANSFER_NATIONAL_CREATED = "billing-collect.new-transfer-national.created"
    TRANSFER_LOCAL_CREATED = "billing-collect.new-transfer-local.created"
    TRANSFER_UPDATED = "billing-collect.transfer.updated"
    TRANSFER_DELETED = "billing-collect.transfer.deleted"
    TRANSFER_ASSOCIATE_CUSTOMER = "billing-collect.associate-customer-transfer.updated"
    TRANSFER_DESASSOCIATE_CUSTOMER = "billing-collect.desassociate-customer-transfer.updated"
    PAYMENT_MANUAL_LOCAL = "billing-collect.payment-manual-local.created"
    PAYMENT_ASSOCIATE = "billing-collect.partial-payment.created.out"
    DEBT_INVOICE = "billing-collect.debt-invoice.updated"
    DEBT_RESERVE = "billing-collect.debt-reserve.updated"
    DEBT_BACK = "billing-collect.debt-back.updated"

DEFAULT_CREDIT_DAYS = 60
DEFAULT_BLOCK_DAYS = 61

AJUSTE_DE_INGRESOS = "AJUSTE DE INGRESOS"


@unique
class Subjects(Enum):
    AFECTACION_DE_INGRESOS = ("019083fa-7f82-760d-bc10-082e16060d6d", "AFECTACION_DE_INGRESOS")
    CANCELACION_DE_DOCUMENTOS = ("019083fa-7f82-7325-995b-928a754a1b64", "CANCELACION_DE_DOCUMENTOS")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj
    DEBT_INVOICE = "billing-collect.debt-invoice.updated"
    DEBT_RESERVE = "billing-collect.debt-reserve.updated"
    DEBT_BACK = "billing-collect.debt-back.updated"

@unique
class Subjects(Enum):
    AFECTACION_DE_INGRESOS = ("019083fa-7f82-760d-bc10-082e16060d6d", "AFECTACION_DE_INGRESOS")
    CANCELACION_DE_DOCUMENTOS = ("019083fa-7f82-7325-995b-928a754a1b64", "CANCELACION_DE_DOCUMENTOS")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj
