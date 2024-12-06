import json
import re
from decimal import Decimal, InvalidOperation
import logging

from sqlalchemy.sql import operators
from sqlalchemy.orm import aliased
from sqlmodel import select, and_


from domain.entities.customers.customer_address_preference import CustomerAddressPreference
from application.actions.invoice.invoice import validate_balance_contract
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_documents_type import CatDocumentsType
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass
from domain.entities.catalogs.business_areas import BusinessAreas
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_meses_sat import CatMesesSat
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.catalogs.cat_periodicidad_sat import CatPeriodicidadSat
from domain.entities.catalogs.cat_productos_servicios_sat import CatProductosServiciosSat
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_tiporelacion_sat import CatTiporelacionSat
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.entities.companies.company import Company
from domain.entities.contracts.contracts import Contract
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customers import Customers
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.invoices import Invoices
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanies
from domain.repositories.base_repository import BaseRepository, criteria_with_operators
from domain.utils.business_constants import Business_constants
from domain.utils.constants import ErrorCode
from domain.utils.data_sanitization_utils import sanatize_data
from domain.utils.validation_data import is_numeric
from infrastructure.session_manager import SessionManager
from domain.entities.catalogs.object_status import ObjectStatus

# import pprint

# import logging
# from colorama import Fore, Style, init

# # Initialize colorama
# init(autoreset=True)

# # Define a custom logging formatter that adds colors
# class CustomFormatter(logging.Formatter):
#     # Colors for different log levels
#     FORMATS = {
#         logging.DEBUG: Fore.BLUE + Style.BRIGHT +"%(message)s" + Style.RESET_ALL,
#         logging.INFO: Fore.GREEN + Style.BRIGHT +"%(message)s" + Style.RESET_ALL,
#         logging.FATAL: Fore.RED + Style.BRIGHT + "%(message)s" + Style.RESET_ALL,
#         logging.WARNING: Fore.YELLOW + Style.BRIGHT + "%(message)s" + Style.RESET_ALL,
#         logging.ERROR: Fore.RED + Style.BRIGHT + "%(message)s" + Style.RESET_ALL,
#         logging.CRITICAL: Fore.MAGENTA + Style.BRIGHT + "%(message)s" + Style.RESET_ALL,
#     }

#     def format(self, record):
#         # Format the log message with colors
#         log_fmt = self.FORMATS.get(record.levelno)

#         # If the message contains long objects, pretty-print them without truncating
#         if isinstance(record.msg, (dict, list)):
#             # Pretty print the object without truncation
#             record.msg = pprint.pformat(record.msg, indent=2, width=80)
#         # For strings longer than 200 characters, just format but don't truncate
#         elif isinstance(record.msg, str):
#             record.msg = record.msg

#         formatter = logging.Formatter(log_fmt)
#         return formatter.format(record)

# # Create a logger
# logger = logging.getLogger("MyLogger")

# # Prevent multiple handlers from being added
# if not logger.hasHandlers():
#     # Create a console handler and set its formatter
#     ch = logging.StreamHandler()
#     ch.setFormatter(CustomFormatter())
#     # Add the handler to the logger
#     logger.addHandler(ch)
    
# # Set logger level
# logger.setLevel(logging.DEBUG)

# # Disable log propagation to avoid duplicates
# logger.propagate = False










# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)


class ValidationErrorCodes:
    MISSING_FIELD = "MISSING_FIELD"
    INVALID_TYPE = "INVALID_TYPE"
    NOT_FOUND = "NOT_FOUND"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    DISCOUNT_GREATER_THAN_PRICE = "DISCOUNT_GREATER_THAN_PRICE"
    INVALID_CALCULATION = "INVALID_CALCULATION"
    CONTRACT_ID_MISMATCH = "CONTRACT_ID_MISMATCH"
    TAX_ID_MISMATCH = "TAX_ID_MISMATCH"
    MONEDA_ID_MISMATCH = "MONEDA_ID_MISMATCH"
    CUSTOMER_ID_MISMATCH_RFC = "CUSTOMER_ID_MISMATCH_RFC"
    CUSTOMER_ID_MISMATCH_ID = "CUSTOMER_ID_MISMATCH_ID"
    JSON_INVALID = "INVALID_JSON"
    TIPOCAMBIO_MUST_BE_ONE_FOR_MXN = "TIPOCAMBIO_MUST_BE_ONE_FOR_MXN"
    TIPOCAMBIO_REQUIRED_FOR_NON_MXN = "TIPOCAMBIO_REQUIRED_FOR_NON_MXN"
    TIPOCAMBIO_MUST_BE_NUMERIC = "TIPOCAMBIO_MUST_BE_NUMERIC"
    OBSERVATIONS_TOO_LONG = "OBSERVATIONS_TOO_LONG"
    CONCEPT_TOO_LONG = 'CONCEPT_TOO_LONG'
    RFC_VALIDATION_DEPENDENCY_FAILED = "RFC_VALIDATION_DEPENDENCY_FAILED"
    INVALID_RFC_FORMAT = "INVALID_RFC_FORMAT"
    RFC_NOT_STRING = "RFC_NOT_STRING"
    TIPORELACION_REQUIRED = "TIPORELACION_REQUIRED"
    UUID_REQUIRED = "UUID_REQUIRED"
    UUID_NOT_FOUND = "UUID_NOT_FOUND"
    INVOICE_NOT_FOUND = "INVOICE_NOT_FOUND"
    CUSTOMER_NOT_FOUND = "CUSTOMER_NOT_FOUND"
    TIPORELACION_NOT_FOUND = "TIPORELACION_NOT_FOUND"
    UUID_VALIDATION_ERROR = "UUID_VALIDATION_ERROR"
    TIPORELACION_VALIDATION_ERROR = "TIPORELACION_VALIDATION_ERROR"
    MEASURE_NOT_FOUND = "MEASURE_NOT_FOUND"
    PRODUCT_NOT_FOUND = "PRODUCT_NOT_FOUND"
    CONTRACT_VALIDATION_FAILED = "CONTRACT_VALIDATION_FAILED"
    CONTRACT_NOT_FOUND = "CONTRACT_NOT_FOUND"
    DEPENDENCY_UUID_TIPORELACION_MISSING = "DEPENDENCY_UUID_TIPORELACION_MISSING"
    DEPENDENCY_TIPORELACION_UUID_MISSING = "DEPENDENCY_TIPORELACION_UUID_MISSING"
    DEPENDENCY_CUENTA_TERCEROS_RFC_CA_MISSING = "DEPENDENCY_CUENTA_TERCEROS_RFC_CA_MISSING"
    DEPENDENCY_CUENTA_TERCEROS_RAZON_CA_MISSING = "DEPENDENCY_CUENTA_TERCEROS_RAZON_CA_MISSING"
    DEPENDENCY_CUENTA_TERCEROS_REGIMEN_CA_MISSING = "DEPENDENCY_CUENTA_TERCEROS_REGIMEN_CA_MISSING"
    DEPENDENCY_CUENTA_TERCEROS_CP_CA_MISSING = "DEPENDENCY_CUENTA_TERCEROS_CP_CA_MISSING"
    DEPENDENCY_MONEDA_MISSING = "DEPENDENCY_MONEDA_MISSING"
    DEPENDENCY_RFC_IO_YEAR_MISSING = "DEPENDENCY_RFC_IO_YEAR_MISSING"
    DEPENDENCY_RFC_IO_PERIODICIDAD_MISSING = "DEPENDENCY_RFC_IO_PERIODICIDAD_MISSING"
    DEPENDENCY_RFC_IO_MONTH_MISSING = "DEPENDENCY_RFC_IO_MONTH_MISSING"

    @classmethod
    def get_specific_code(cls, base_code, field_name):
        return f"{base_code}_{field_name.upper()}"


    





























# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################### M A I N - F U N C T I O N ##################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################

fieldcounter = 0












        
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ####################### M E T O D O S ############################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################
# ##################################################################################################################################################

from sqlmodel import SQLModel



def serialize_sqlmodel_obj(obj):
    """
    Recursively serializes SQLModel instances using Pydantic's .dict() method.
    Handles nested structures and standard data types.
    """
    if isinstance(obj, list):
        return [serialize_sqlmodel_obj(item) for item in obj]
    elif isinstance(obj, dict):
        return {key: serialize_sqlmodel_obj(value) for key, value in obj.items()}
    elif isinstance(obj, SQLModel):
        return obj.model_dump()
    else:
        return obj


def clean_data(data):
    if isinstance(data, list):
        return [clean_data(item) for item in data]
    elif isinstance(data, dict):
        return {
            k: clean_data(v)
            for k, v in data.items()
            if k != '_sa_instance_state' and not k.startswith('_')
        }
    else:
        return data




def add_error(record_errors, field, code, message):
    specific_code = ValidationErrorCodes.get_specific_code(code, field)
    record_errors[field] = {
        "error": True,
        "code": specific_code,
        "message": message
    }





def validate_customer_address_preference(record, record_errors, data_storage, session):
    logger.warning(f'000X - Validate customer address preference \n DATA_STORAGE: {data_storage} ' )

    """
    Valida que exista una entrada en customer_address_preference para el customer_name_id dado.
    """
    customer = data_storage.get('ID')
    customer_names = data_storage.get('RFC')
    logger.critical(f'0003 - Validate customer address preference \n customer: {customer} , customer_names:  {customer_names}' )

    if not customer or not customer_names:
        return

    customer_id = customer[0].get('customer_id') if isinstance(customer, list) else customer.get('customer_id')
    logger.critical(f'0003 - Validate customer address preference \n customer_ID: {customer_id} ' )

    if not customer_id:
        add_error(
            record_errors,
            'ID',
            ValidationErrorCodes.MISSING_FIELD,
            "No se pudo obtener 'customer_id' del campo 'ID'."
        )
        return

    customer_name_id = customer_names[0].get('customer_name_id') if isinstance(customer_names,
                                                                               list) else customer_names.get(
        'customer_name_id')
    logger.error(f'customer_name_id : {customer_name_id}')
    if not customer_name_id:
        add_error(
            record_errors,
            'RFC',
            ValidationErrorCodes.MISSING_FIELD,
            "No se pudo obtener 'customer_name_id' del campo 'RFC'."
        )
        return

    address_pref = validate(
        session,
        CustomerAddressPreference,
        {"customer_name_id": (operators.eq, clean_record_value(customer_name_id))},
        "CUSTOMER_ADDRESS_PREFERENCE"
    )
    logger.error(f'address_pref : {address_pref}')

    if not address_pref:
        error_message = "No se encontraron datos en 'customer_address_preference' para el 'customer_name_id' proporcionado."
        add_error(
            record_errors,
            'ID',
            ValidationErrorCodes.DEPENDENCY_MISSING,
            f"Dependencia fallida: {error_message}"
        )
        add_error(
            record_errors,
            'RFC',
            ValidationErrorCodes.DEPENDENCY_MISSING,
            f"Dependencia fallida: {error_message}"
        )


def validate_invoice_cuenta_terceros(record, record_errors):
    required_cuenta_terceros_fields = ["RFC_CA", "RAZON_CA", "REGIMEN_CA", "CP_CA"]

    has_any_cuenta_terceros_field = any(record.get(field) for field in required_cuenta_terceros_fields)
    logger.debug(f'0011 - validate_invoice_cuenta_terceros, has_any_cuenta_terceros_field: {has_any_cuenta_terceros_field}')


    if has_any_cuenta_terceros_field:
        for field in required_cuenta_terceros_fields:
            if not record.get(field):
                add_error(
                    record_errors,
                    field,
                    ValidationErrorCodes.MISSING_FIELD,
                    f"El campo '{field}' es requerido cuando se proporciona cualquier campo de Cuenta Terceros."
                )


def validate_tipocambio(record, record_errors):
    moneda = record.get('MONEDA')
    tipocambio = record.get('TIPOCAMBIO')
    logger.error(f'0012 - validate_tipocambio, MONEDA: {moneda}, tipocambio: {tipocambio}')

    if moneda == 'MXN':
        if tipocambio != '1':
            add_error(
                record_errors,
                'TIPOCAMBIO',
                ValidationErrorCodes.TIPOCAMBIO_MUST_BE_ONE_FOR_MXN,
                "TIPOCAMBIO debe ser 1 cuando MONEDA es MXN."
            )
    else:
        if tipocambio is None or tipocambio == '':
            add_error(
                record_errors,
                'TIPOCAMBIO',
                ValidationErrorCodes.TIPOCAMBIO_REQUIRED_FOR_NON_MXN,
                "TIPOCAMBIO es requerido cuando MONEDA no es MXN."
            )
        else:
            try:
                tipocambio_float = float(tipocambio)
                if tipocambio_float <= 0:
                    add_error(
                        record_errors,
                        'TIPOCAMBIO',
                        ValidationErrorCodes.TIPOCAMBIO_REQUIRED_FOR_NON_MXN,
                        "TIPOCAMBIO debe ser mayor que 0 cuando MONEDA no es MXN."
                    )
            except ValueError:
                add_error(
                    record_errors,
                    'TIPOCAMBIO',
                    ValidationErrorCodes.TIPOCAMBIO_MUST_BE_NUMERIC,
                    "TIPOCAMBIO debe ser un valor numérico."
                )


def validate_contrato_based_on_cc(record, record_errors, is_contrato_required):
    cc = record.get('CC')
    contrato = record.get('CONTRATO')
    logger.debug(f'0008 - hitting validate_contrato_based_on_cc \n\n\n COST_CENTER CC:{cc} -- CONTRATO: {contrato} -- IS CONTRATO REQUIRED: {is_contrato_required}')

    if not cc or cc.strip() == '':
        if is_contrato_required:
            if not contrato or contrato.strip() == '':
                add_error(
                    record_errors,
                    'CONTRATO',
                    ValidationErrorCodes.MISSING_FIELD,
                    "El campo 'CONTRATO' es requerido cuando 'CC' no está proporcionado."
                )
    else:
        if not contrato or contrato.strip() == '':
            record.pop('CONTRATO', None)


def validate_rfc(record, record_errors, data_storage):
    logger.info('00XX - hitting VALIDATE RFC method')
                #  ndata storage:', data_storage, '\n\n record:', record)
    if "ID" not in data_storage or not data_storage["ID"]:
        add_error(
            record_errors,
            "RFC",
            ValidationErrorCodes.RFC_VALIDATION_DEPENDENCY_FAILED,
            "La validación de RFC falló porque 'ID' está ausente o es inválido."
        )
        return

    rfc = record.get("RFC")
    # logger.critical(f'0004 VALIDATE RFC - RFC: {rfc}' )

    if rfc and isinstance(rfc, str):
        rfc_cleaned = rfc.replace("-", "").strip()
        rfc_regex = re.compile(r'^(?:[A-ZÑ&]{3}|[A-ZÑ&]{4})\d{6}(?:[0-9A-Z]{3})$')

        if not rfc_regex.match(rfc_cleaned):
            add_error(
                record_errors,
                "RFC",
                ValidationErrorCodes.INVALID_RFC_FORMAT,
                "El formato de RFC es inválido."
            )
        else:
            record["RFC"] = rfc_cleaned
    else:
        add_error(
            record_errors,
            "RFC",
            ValidationErrorCodes.RFC_NOT_STRING,
            "RFC debe ser una cadena de texto."
        )


def validate_public_general(record, session, record_errors, data_storage):
    rfc = record.get('RFC')

    is_rfc_public = rfc == Business_constants.RFC_GENERAL_PUBLIC
    data_storage['is_rfc_public'] = is_rfc_public

    if is_rfc_public:
        io_year = record.get('IO_YEAR')
        if isinstance(io_year, str) and re.fullmatch(r'\d{4}', io_year):
            pass
        else:
            add_error(
                record_errors,
                "IO_YEAR",
                ValidationErrorCodes.INVALID_CALCULATION,
                "IO_YEAR debe ser un año de 4 dígitos."
            )

        validate_field("IO_PERIODICIDAD", record, session, record_errors, data_storage)
        validate_field("IO_MONTH", record, session, record_errors, data_storage)

    else:
        if record.get('IO_YEAR'):
            add_error(
                record_errors,
                "IO_YEAR",
                ValidationErrorCodes.INVALID_CALCULATION,
                "IO_YEAR no puede estar presente si RFC no es público en general."
            )
        if record.get('IO_PERIODICIDAD'):
            add_error(
                record_errors,
                "IO_PERIODICIDAD",
                ValidationErrorCodes.INVALID_CALCULATION,
                "IO_PERIODICIDAD no puede estar presente si RFC no es público en general."
            )
        if record.get('IO_MONTH'):
            add_error(
                record_errors,
                "IO_MONTH",
                ValidationErrorCodes.INVALID_CALCULATION,
                "IO_MONTH no puede estar presente si RFC no es público en general."
            )


def validation_for_cfdis_relationship(record, session, record_errors, data_storage={}):
    uuid_postmark = record.get("UUID")
    tiporelacion_sat = record.get("TIPORELACION")

    if not uuid_postmark and not tiporelacion_sat:
        return

    if uuid_postmark and not tiporelacion_sat:
        add_error(
            record_errors,
            "TIPORELACION",
            ValidationErrorCodes.TIPORELACION_REQUIRED,
            "TIPORELACION es requerido cuando se proporciona UUID."
        )
        return

    if tiporelacion_sat and not uuid_postmark:
        add_error(
            record_errors,
            "UUID",
            ValidationErrorCodes.UUID_REQUIRED,
            "UUID es requerido cuando se proporciona TIPORELACION."
        )
        return

    try:
        if uuid_postmark:
            uuid_result = validate(
                session,
                ElectronicPostmark,
                {"uuid_postmark": (operators.eq, uuid_postmark)},
                "UUID",
                joins=[
                    (CatDocumentsType, ElectronicPostmark.cat_document_type_id, CatDocumentsType.cat_document_type_id)
                ],
                additional_criteria={
                    CatDocumentsType: {
                        "long_name": (operators.eq, 'FACTURA')
                    }
                }
            )
            if not uuid_result:
                add_error(
                    record_errors,
                    "UUID",
                    ValidationErrorCodes.UUID_NOT_FOUND,
                    f"UUID '{uuid_postmark}' no fue encontrado."
                )
                return

            invoice_id = uuid_result[0].get('cfdi_id')

            if invoice_id:
                customer_result = validate(
                    session,
                    Invoices,
                    {"invoice_id": (operators.eq, invoice_id)},
                    "INVOICES"
                )
                if not customer_result:
                    add_error(
                        record_errors,
                        "UUID",
                        ValidationErrorCodes.INVOICE_NOT_FOUND,
                        "La factura asociada con el UUID proporcionado no fue encontrada."
                    )
                    return

                customer_id = customer_result[0].get('customer_id')
                if customer_id:
                    customer_result = validate(
                        session,
                        Customers,
                        {"customer_id": (operators.eq, customer_id)},
                        "CUSTOMERS"
                    )
                    if not customer_result:
                        add_error(
                            record_errors,
                            "UUID",
                            ValidationErrorCodes.CUSTOMER_NOT_FOUND,
                            "El cliente asociado con la factura no fue encontrado."
                        )
                    else:
                        data_storage["CUSTOMERS"] = customer_result
                        logger.info(f"Customer result: {customer_result}")

    except Exception as e:
        add_error(
            record_errors,
            "UUID",
            ValidationErrorCodes.UUID_VALIDATION_ERROR,
            f"Ocurrió un error durante la validación de UUID: {str(e)}"
        )

    try:
        if tiporelacion_sat:
            tiporelacion_result = validate(
                session,
                CatTiporelacionSat,
                {"tiporelacion_sat": (operators.eq, tiporelacion_sat)},
                "TIPORELACION"
            )

            if not tiporelacion_result:
                add_error(
                    record_errors,
                    "TIPORELACION",
                    ValidationErrorCodes.TIPORELACION_NOT_FOUND,
                    f"TIPORELACION '{tiporelacion_sat}' no fue encontrado."
                )

    except Exception as e:
        add_error(
            record_errors,
            "TIPORELACION",
            ValidationErrorCodes.TIPORELACION_VALIDATION_ERROR,
            f"Ocurrió un error durante la validación de TIPORELACION: {str(e)}"
        )


def validate_main_record_fields(record, record_errors):
    logger.info(f'0010 - validate_main_record_fields, record: {record}, record_errors: {record_errors}')
    fields_to_validate = [
         "ID", "RFC", "TASA_IVA","MONEDA",
        "RI", 
        "TIPOINGRESO","TIPOFACT", "SUBTIPOFACT", "CLASEOPERACION", 
        "CP", "USO", "MPAGO",
        "SERIE",
        "OBSERVACIONES","FORMA","AREA", "SOLICITAFACT"
    ]

    for field in fields_to_validate:
        if field not in record or not record[field]:
            add_error(
                record_errors,
                field,
                ValidationErrorCodes.MISSING_FIELD,
                f"El campo '{field}' es requerido."
            )


def validate_observations(record, record_errors):
    observations = record.get("OBSERVACIONES")
    if observations and len(observations) > 250:
        add_error(
            record_errors,
            "OBSERVACIONES",
            ValidationErrorCodes.OBSERVATIONS_TOO_LONG,
            "OBSERVACIONES no puede exceder 250 caracteres."
        )

def validate_solicitafact(record, record_errors):
    solicitafact = record.get("SOLICITAFACT")
    if solicitafact and len(solicitafact) > 40:
        add_error(
            record_errors,
            "SOLICITAFACT",
            ValidationErrorCodes.OBSERVATIONS_TOO_LONG,
            "SOLICITAFACT no puede exceder 40 caracteres."
        )


def validate_batch_invoice_details(record, record_errors, session, data_storage):
    logger.error('0024 - HITTING validate_batch_invoice_details')
    detail_fields_to_validate = ["CANTIDAD", "PRECIOUNITARIO", "DESCUENTO", "PRODUCTO", "MEDIDA", "CONCEPTO"]

    if 'BatchInvoiceDetailData' not in record or not isinstance(record['BatchInvoiceDetailData'], list):
        record_errors['BatchInvoiceDetailData'] = [{
            "Detalle_1": {
                field: {
                    "error": True,
                    "code": ValidationErrorCodes.MISSING_FIELD,
                    "message": f"El campo '{field}' es requerido en los detalles."
                }
                for field in detail_fields_to_validate
            }
        }]
        data_storage['BatchInvoiceDetailData'] = []
    else:
        subtotal_calculado = 0.0
        details_data = []
        for idx, detail in enumerate(record['BatchInvoiceDetailData']):
            detail_errors = {}
            detail_data = {}
            cantidad = detail.get("CANTIDAD")
            logger.fatal(f'0026 - CANTIDAD - DENTRO DE BatchInvoiceDetailData - {cantidad}')
            if cantidad is None or cantidad == '':
                add_error(
                    detail_errors,
                    "CANTIDAD",
                    ValidationErrorCodes.MISSING_FIELD,
                    "El campo 'CANTIDAD' es requerido."
                )
            else:
                try:
                    cantidad = float(cantidad)
                    if cantidad <= 0:
                        add_error(
                            detail_errors,
                            "CANTIDAD",
                            ValidationErrorCodes.INVALID_TYPE,
                            "CANTIDAD debe ser mayor que 0."
                        )
                    else:
                        detail_data["CANTIDAD"] = cantidad
                except (ValueError, TypeError):
                    add_error(
                        detail_errors,
                        "CANTIDAD",
                        ValidationErrorCodes.INVALID_TYPE,
                        "CANTIDAD debe ser un número válido."
                    )

            precio_unitario = detail.get("PRECIOUNITARIO")
            logger.fatal(f'0027 - PRECIOUNITARIO - DENTRO DE BatchInvoiceDetailData - {precio_unitario}')

            if precio_unitario is None or precio_unitario == '':
                add_error(
                    detail_errors,
                    "PRECIOUNITARIO",
                    ValidationErrorCodes.MISSING_FIELD,
                    "El campo 'PRECIOUNITARIO' es requerido."
                )
            else:
                try:
                    precio_unitario = float(precio_unitario)
                    if precio_unitario < 0:
                        add_error(
                            detail_errors,
                            "PRECIOUNITARIO",
                            ValidationErrorCodes.INVALID_TYPE,
                            "PRECIOUNITARIO no puede ser negativo."
                        )
                    else:
                        detail_data["PRECIOUNITARIO"] = precio_unitario
                except (ValueError, TypeError):
                    add_error(
                        detail_errors,
                        "PRECIOUNITARIO",
                        ValidationErrorCodes.INVALID_TYPE,
                        "PRECIOUNITARIO debe ser un número válido."
                    )

            descuento = detail.get("DESCUENTO")
            logger.fatal(f'0028 - DESCUENTO -  DENTRO DE BatchInvoiceDetailData - {descuento}')
            if descuento is None or descuento == '':
                descuento = 0.0
                detail_data["DESCUENTO"] = descuento
            else:
                try:
                    descuento = float(descuento)
                    if descuento < 0:
                        add_error(
                            detail_errors,
                            "DESCUENTO",
                            ValidationErrorCodes.INVALID_TYPE,
                            "DESCUENTO no puede ser negativo."
                        )
                    else:
                        detail_data["DESCUENTO"] = descuento
                except (ValueError, TypeError):
                    add_error(
                        detail_errors,
                        "DESCUENTO",
                        ValidationErrorCodes.INVALID_TYPE,
                        "DESCUENTO debe ser un número válido."
                    )

            producto = detail.get("PRODUCTO")
            logger.fatal(f'0029 - PRODUCTO -  DENTRO DE BatchInvoiceDetailData - {producto}')

            if not producto:
                add_error(
                    detail_errors,
                    "PRODUCTO",
                    ValidationErrorCodes.MISSING_FIELD,
                    "El campo 'PRODUCTO' es requerido."
                )
            else:
                product_valid = validate_product(detail, session, detail_errors)
                if product_valid:
                    product_id = detail.get("PRODUCTO")
                    if product_id:
                        product = validate(
                            session,
                            CatProductosServiciosSat,
                            {"cat_producto_servicio": (operators.eq, clean_record_value(product_id))},
                            "PRODUCTO",
                        )
                        detail_data['PRODUCTO'] = product

            medida = detail.get("MEDIDA")
            logger.fatal(f'0030 - MEDIDA -  DENTRO DE BatchInvoiceDetailData - {medida}')

            if not medida:
                add_error(
                    detail_errors,
                    "MEDIDA",
                    ValidationErrorCodes.MISSING_FIELD,
                    "El campo 'MEDIDA' es requerido."
                )
            else:
                medida_valid = validate_medida(detail, session, detail_errors)
                if medida_valid:
                    medida_id = detail.get("MEDIDA")
                    if medida_id:
                        medida = validate(
                            session,
                            CatClaveunidadSat,
                            {"claveunidad_sat": (operators.eq, clean_record_value(medida_id))},
                            "MEDIDA",
                        )
                        detail_data['MEDIDA'] = medida

            concepto = detail.get("CONCEPTO")
            logger.fatal(f'0030 - CONCEPTO -  DENTRO DE BatchInvoiceDetailData - {concepto}')

            if not concepto:
                add_error(
                    detail_errors,
                    "CONCEPTO",
                    ValidationErrorCodes.MISSING_FIELD,
                    "El campo 'CONCEPTO' es requerido."
                )
            else:
                medida_valid = validate_medida(detail, session, detail_errors)
                if medida_valid:
                    medida_id = detail.get("MEDIDA")
                    if medida_id:
                        medida = validate(
                            session,
                            CatClaveunidadSat,
                            {"claveunidad_sat": (operators.eq, clean_record_value(medida_id))},
                            "MEDIDA",
                        )
                        detail_data['MEDIDA'] = medida


            if ("DESCUENTO" not in detail_errors) and ("PRECIOUNITARIO" not in detail_errors):
                try:
                    if descuento > precio_unitario:
                        add_error(
                            detail_errors,
                            "DESCUENTO",
                            ValidationErrorCodes.DISCOUNT_GREATER_THAN_PRICE,
                            "DESCUENTO no puede ser mayor que PRECIOUNITARIO."
                        )
                except UnboundLocalError:
                    pass

            if ("CANTIDAD" not in detail_errors and
                    "PRECIOUNITARIO" not in detail_errors and
                    "DESCUENTO" not in detail_errors):
                try:
                    subtotal_detalle = (cantidad * precio_unitario) - descuento
                    subtotal_calculado += subtotal_detalle
                    detail_data['subtotal_detalle'] = subtotal_detalle
                except Exception as e:
                    add_error(
                        detail_errors,
                        "CALCULATION_ERROR",
                        ValidationErrorCodes.INVALID_CALCULATION,
                        f"Error al calcular el subtotal para el detalle: {str(e)}"
                    )

            if detail_errors:
                if 'BatchInvoiceDetailData' not in record_errors:
                    record_errors['BatchInvoiceDetailData'] = []
                record_errors['BatchInvoiceDetailData'].append({
                    f"Detalle_{idx + 1}": detail_errors
                })
            else:
                details_data.append(detail_data)

        logger.info(f"Subtotal total calculado: {subtotal_calculado}\n\n")
        data_storage['BatchInvoiceDetailData'] = details_data
        logger.info(f"0031 DATA BEFORE TRY FUNCTION: DETAILS_DATA > {details_data}\n\n")

        try:
            is_rfc_public = data_storage.get('is_rfc_public', False)
            logger.warning(f"XOXO IS_RFC_PUBLIC INSIDE TRY FUNCTION: {is_rfc_public}\n\n")

            if 'CONTRATO' in data_storage and data_storage['CONTRATO']:
                with SessionManager() as session_manager:
                    available_to_bill, failed_contract_name = validate_balance_contract(
                        record['CONTRATO'], subtotal_calculado, session_manager, 'short_name'
                    )
                    logger.info(f"Available to bill: {available_to_bill}, Failed contract: {failed_contract_name}")
                    if not available_to_bill:
                        add_error(
                            record_errors,
                            'CONTRATO',
                            ValidationErrorCodes.CONTRACT_VALIDATION_FAILED,
                            f"El contrato '{record['CONTRATO']}' no tiene saldo suficiente."
                        )
            else:
                # REMOVING NOT AND SETS IS_RFC_PUBLIC AS TRUE
                if is_rfc_public:
                    add_error(
                        record_errors,
                        'CONTRATO',
                        ValidationErrorCodes.CONTRACT_NOT_FOUND,
                        "El contrato no se encontró en data_storage."
                    )
        except Exception as e:
            add_error(
                record_errors,
                'CONTRATO',
                ValidationErrorCodes.CONTRACT_VALIDATION_FAILED,
                f"La validación del contrato falló: {str(e)}"
            )


def validate_medida(detail, session, errors):
    medida_id = detail.get("MEDIDA")
    if medida_id:
        medida = validate(
            session,
            CatClaveunidadSat,
            {"claveunidad_sat": (operators.eq, clean_record_value(medida_id))},
            "MEDIDA",
        )
        if not medida:
            add_error(
                errors,
                "MEDIDA",
                ValidationErrorCodes.MEASURE_NOT_FOUND,
                f"El valor '{medida_id}' para el campo 'MEDIDA' no fue encontrado."
            )
            return False
        return True
    return False

def validate_concepto(detail, errors):
    concepto_detail = detail.get("CONCEPTO")
    if not concepto_detail:
        return False
    if len(concepto_detail) > 250:
        add_error(
            errors,
            "CONCEPTO",
            ValidationErrorCodes.CONCEPTO_TOO_LONG,
            "CONCEPTO no puede exceder 250 caracteres."
        )
    return True



def validate_numeric_field(detail, field_name, errors, greater_than_zero=False, non_negative=False):
    value = detail.get(field_name)
    if value is not None and value != '':
        if not is_numeric(value):
            add_error(
                errors,
                field_name,
                f"INVALID_{field_name.upper()}_TYPE",
                f"El campo '{field_name}' debe ser un valor numérico."
            )
        else:
            num_value = float(value)
            if greater_than_zero and num_value <= 0:
                add_error(
                    errors,
                    field_name,
                    f"INVALID_{field_name.upper()}",
                    f"El campo '{field_name}' debe ser mayor que 0."
                )
            if non_negative and num_value < 0:
                add_error(
                    errors,
                    field_name,
                    f"INVALID_{field_name.upper()}",
                    f"El campo '{field_name}' no puede ser negativo."
                )


def validate_product(detail, session, errors):
    product_id = detail.get("PRODUCTO")
    if product_id:
        product = validate(
            session,
            CatProductosServiciosSat,
            {"cat_producto_servicio": (operators.eq, clean_record_value(product_id))},
            "PRODUCTO",
        )
        if not product:
            add_error(
                errors,
                "PRODUCTO",
                ValidationErrorCodes.PRODUCT_NOT_FOUND,
                f"El valor '{product_id}' para el campo 'PRODUCTO' no fue encontrado."
            )
            return False
        return True
    return False


def clean_record_value(value):
    if isinstance(value, dict) and value.get('error'):
        return ""
    if isinstance(value, str):
        return value.strip()
    return value


def validate(
        session,
        model,
        criteria,
        data_key: str,
        joins=None,
        additional_criteria=None,
        selected_columns=None,
        distinct_results=False,
):
    filters = criteria_with_operators(model, criteria)
    if not filters:
        return None

    repository = BaseRepository(model, session)
    result = repository.find_by_with_joins(
        filters, joins, additional_criteria, selected_columns, distinct_results
    )

    if not result:
        return None

    result = sanatize_data(result)
    return result


def validate_field(field_name, record, session, record_errors, data_storage={}, is_rfc_public=False):
    global fieldcounter
    fieldcounter += 1
    logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')
    logger.debug(f'XXXX -VALIDATING FIELDS RECORD {record}')
    # logger.critical(f'DATA_STORAGE: {data_storage}')

    logger.info(f'0009 - VALIDATING FIELD #{fieldcounter} - {field_name}  \n FIELD NAME:{field_name},\n record_errors: {record_errors}, \n')
    logger.fatal(f'\n-------------------------------- Q U E R Y #{fieldcounter} - {field_name} --------------------------------\n')
   
   
    if field_name == "SERIE":
        SubsidiaryCompanies_alias1 = aliased(SubsidiaryCompanies)
        SubsidiaryCompanies_alias2 = aliased(SubsidiaryCompanies)
    else:
        SubsidiaryCompanies_alias1 = SubsidiaryCompanies
        SubsidiaryCompanies_alias2 = SubsidiaryCompanies

   
   
   
   
   
   
   
    # if field_name == "SERIE":
    #     SubsidiaryCompanies_alias1 = aliased(SubsidiaryCompanies)
    #     SubsidiaryCompanies_alias2 = aliased(SubsidiaryCompanies)



    # if "SERIE" not in data_storage or not data_storage["SERIE"]:
    #     logger.critical(f'XX01 - ADDING ERROR!')
    #     add_error(
    #         record_errors,
    #         "RI",
    #         ValidationErrorCodes.NOT_FOUND,
    #         "El campo 'SERIE' debe ser validado antes de 'RI'."
    #     )
    #     # return
    # logger.critical(f'XX02 - DATA_STORAGE {data_storage}!')

    # # Retrieve 'company_id' from 'SERIE' validation
    # serie_result = data_storage["SERIE"][0]  # Get the first result
    # logger.critical(f'XX03 - SERIE RESULT {serie_result}!')
    # company_id = serie_result.get('company_id', None)
    # logger.critical(f'XX00 - company_id {company_id}!')

    # if not company_id:
    #     logger.critical(f'XX00 - NOT company_id!')
    #     add_error(
    #         record_errors,
    #         "RI",
    #         ValidationErrorCodes.NOT_FOUND,
    #         "No se pudo obtener 'company_id' desde 'SERIE'."
    #     )
    #     return
    














    # if field_name == "RI":
    #     if "SERIE" in data_storage and data_storage["SERIE"]:
    #         logger.critical('ACTIVADO')
    #         # Assuming 'data_storage["SERIE"]' is a list of results
    #         serie_result = data_storage["SERIE"][0]  # Get the first result
    #         company_id = getattr(serie_result, 'company_id', None)
    #         if not company_id:
    #             add_error(
    #                 record_errors,
    #                 "RI",
    #                 ValidationErrorCodes.NOT_FOUND,
    #                 "No se pudo obtener 'company_id' desde 'SERIE'."
    #             )
    #             return
    #     else:
    #         add_error(
    #             record_errors,
    #             "RI",
    #             ValidationErrorCodes.NOT_FOUND,
    #             "El campo 'SERIE' debe ser validado antes de 'RI'."
    #         )
    #         return
        
    field_validations = {

        "ID": {
            "model": Customers,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("ID"))),
                "object_status_id": (
                    operators.eq,
                    
                    "01905186-4fed-7080-aeee-9c71a939f69a",
                    # "01905186-4ff0-7041-93a3-404eff394ff9",

                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
        },
        "RFC": {
            "model": CustomerNames,
            "criteria": {
                "rfc": (operators.eq, clean_record_value(record.get("RFC"))),
                "subsidiary_id": (
                    operators.eq,
                    "019055d0-7a3c-7972-87f3-b52706b4fc67"
                ),
                "object_status_id": (
                operators.eq,
                # "01905186-4fed-7080-aeee-9c71a939f69a",
                "01905186-4ff0-7041-93a3-404eff394ff9",
                ),

            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
        },
        "TASA_IVA": {
            "model": CatTaxes,
            "criteria": {
                "tax_number": (operators.eq, clean_record_value(record.get("TASA_IVA"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": float,
        },
        "MONEDA": {
            "model": CatMonedaSat,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("MONEDA"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
        },
        "FORMA": {
            "model": CatFormaPagoSat,
            "criteria": {
                "formapago_sat": (operators.eq, clean_record_value(record.get("FORMA"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
            "update_fields": {
                "cat_formapago_sat_id": "cat_formapago_sat_id",
                "tax_number": "tax_number",
            },
        },
        # "RI": {
        #     "model": Company,
        #     "criteria": {
        #         "ri": (
        #             operators.eq,
        #             clean_record_value(record.get("RI"))
        #         ),
        #     "company_id": (operators.eq, company_id),
        #     },
        #     "joins": [
        #         (
        #             SubsidiaryCompanies,
        #             Company.company_id,
        #             SubsidiaryCompanies.company_id
        #         ),
        #     ],
        #     "additional_criteria": {
        #         SubsidiaryCompanies: {
        #             "subsidiary_id": (
        #                 operators.eq,
        #                 "019055d0-7a3c-7972-87f3-b52706b4fc67"
        #             ),
        #         },
        #     },
        #     "required": True,
        #     "expected_type": str,
        #     "update_fields": {"company_id": "company_id"},
        # },

        "AREA": {
            "model": BusinessAreas,
            "criteria": {"short_name": (operators.eq, clean_record_value(record.get("AREA")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
        },
        "TIPOINGRESO": {
            "model": CatPaymentInvoice,
            "criteria": {
                "name": (operators.eq, clean_record_value(record.get("TIPOINGRESO"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
        },
        "TIPOFACT": {
            "model": CatInvoicingTypes,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("TIPOFACT"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": [
                (
                    CatInvoiceSubTypes,
                    CatInvoiceSubTypes.cat_invoice_type_id,
                    CatInvoicingTypes.cat_invoice_type_id,
                ),
                (
                    CatInvoiceOperationClass,
                    CatInvoiceOperationClass.cat_invoice_subcategory_id,
                    CatInvoiceSubTypes.cat_invoice_subcategory_id,
                ),
            ],
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
        },
        "SUBTIPOFACT": {
            "model": CatInvoiceSubTypes,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("SUBTIPOFACT"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
            "update_fields": {
                "cat_invoice_subcategory_id": "cat_invoice_subcategory_id"
            },
        },
        "CLASEOPERACION": {
            "model": CatInvoiceOperationClass,
            "criteria": {
                "short_name": (
                    operators.eq,
                    clean_record_value(record.get("CLASEOPERACION")),
                ),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
            "update_fields": {
                "cat_invoice_operation_class_id": "cat_invoice_operation_class_id"
            },
        },
        "CONTRATO": {
            "model": Contract,
            "criteria": {"short_name": (operators.eq, clean_record_value(record.get("CONTRATO")))},
            "joins": None,
            "additional_criteria": None,
            "required": not is_rfc_public,
            "expected_type": str,
            "update_fields": {"short_name": "short_name"},
        },
        "CP": {
            "model": CustomerAddress,
            "criteria": {"zip_code": (operators.eq, clean_record_value(record.get("CP")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
            "update_fields": {
                "state": "state",
                "street": "street",
                "neighborhood": "neighborhood",
                "outdoor_number": "outdoor_number",
                "indoor_number": "indoor_number",
                "country": "country",
                "locality": "locality",
                "borough": "borough",
            },
        },
        "USO": {
            "model": CatUsocfdiSat,
            "criteria": {
                "usocfdi_sat": (operators.eq, clean_record_value(record.get("USO"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
            "update_fields": {"cat_usocfdi_sat_id": "cat_usocfdi_sat_id"},
        },
        "MPAGO": {
            "model": CatMetodoPagoSat,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("MPAGO"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
            "update_fields": {
                "cat_metodopago_sat_id": "cat_metodopago_sat_id",
            },
        },
        "SERIE": {
            "model": CatSeries,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("SERIE"))),
                "is_electronic": (operators.eq, True),
                "cat_document_type_id": (operators.eq, "019051c3-b390-7e3a-bf88-1eb4b8bd424d"),
                "subsidiary_id": (operators.eq, "019055d0-7a3c-7972-87f3-b52706b4fc67"),
            },
            "joins": [
    # Join with Company
                (
                    Company,
                    CatSeries.company_id,
                    Company.company_id,
                ),
    # Join with SubsidiaryCompanies on two conditions
                (
                    SubsidiaryCompanies_alias1,
                    CatSeries.subsidiary_id,
                    SubsidiaryCompanies_alias1.subsidiary_id,
                ),
            # Join with SubsidiaryCompanies_alias2 on company_id
                (
                    SubsidiaryCompanies_alias2,
                    Company.company_id,
                    SubsidiaryCompanies_alias2.company_id,
                ),
    # Join with ObjectStatus
                (
                    ObjectStatus,
                    CatSeries.object_status_id,
                    ObjectStatus.object_status_id,
                ),
       
            ],
            "additional_criteria": {
                ObjectStatus: {
                    "cat_object_id": (operators.eq, "019050f1-d0a3-7f6f-ad49-a7dba45765a4"),
                    "cat_status_id": (operators.eq, "01905161-6f94-7e38-98ff-f0d5a55d4c72"),
                },
                  Company: {
                    "ri": (
                        operators.eq, 
                        clean_record_value(record.get("RI"))
                    ),
                },
            },
            "required": True,
            "expected_type": str,
            "update_fields": {
                "cat_serie_id": "cat_serie_id",
                "company_id": "company_id",
            },
        },

        "PRODUCTO": {
            "model": CatProductosServiciosSat,
            "criteria": {
                "cat_producto_servicio": (
                    operators.eq,
                    clean_record_value(record.get("PRODUCTO")),
                )
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
            "update_fields": {
                "cat_producto_servicio_id": "cat_producto_servicio_id",
            },
        },
        "MEDIDA": {
            "model": CatClaveunidadSat,
            "criteria": {
                "claveunidad_sat": (operators.eq, clean_record_value(record.get("MEDIDA"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
            "selected_columns": [
                CatClaveunidadSat.claveunidad_sat
            ],
        },
        "REGIMEN_CA": {
            "model": CatRegimenfiscalSat,
            "criteria": {
                "regimenfiscal_sat": (operators.eq, clean_record_value(record.get("REGIMEN_CA"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
            "selected_columns": [
                CatRegimenfiscalSat.regimenfiscal_sat,
            ],
        },
        "IO_PERIODICIDAD": {
            "model": CatPeriodicidadSat,
            "criteria": {"periodicidad_sat": (operators.eq, clean_record_value(record.get("IO_PERIODICIDAD")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
        },
        "IO_MONTH": {
            "model": CatMesesSat,
            "criteria": {"meses_sat": (operators.eq, clean_record_value(record.get("IO_MONTH")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
        }
   
    }

    validation = field_validations.get(field_name)

    logger.critical(f'XXX1 - {field_name} VALIDATION: {validation}')

    if not validation:
        logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')

        logger.warning(f"No hay reglas de validación definidas para el campo '{field_name}'. Se omitirá.")
        return
# ADDING NOT IN IS_RFC_PUBLIC
    logger.error(f'////////////////////////////////////x0001{is_rfc_public}')
    if field_name == "CONTRATO" and not is_rfc_public:
        logger.error(f'////////////////////////////////////x0002{not is_rfc_public}')
        if not record.get("CONTRATO"):
            logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')


            logger.info(
                f"Se omitirá la validación de 'CONTRATO' ya que es opcional cuando el RFC es público en general.")
            return

    required = validation.get("required", False)

    if required:
        if field_name not in record or not record[field_name]:
            add_error(
                record_errors,
                field_name,
                ValidationErrorCodes.MISSING_FIELD,
                f"El campo '{field_name}' es requerido."
            )
            return

    expected_type = validation.get("expected_type")
    field_value = record.get(field_name)
    logger.debug(f'>>>>>> FIELD VALUE AFTER VALIDATION >>>>>>   {field_name} : {field_value}\n')


    if expected_type:
        if expected_type == float:
            if field_value is None or field_value == '':
                if required:
                    add_error(
                        record_errors,
                        field_name,
                        ValidationErrorCodes.MISSING_FIELD,
                        f"El campo '{field_name}' es requerido."
                    )
            else:
                try:
                    converted_value = float(field_value)
                    data_storage[field_name] = converted_value
                except (ValueError, TypeError):
                    add_error(
                        record_errors,
                        field_name,
                        ValidationErrorCodes.INVALID_TYPE,
                        f"El campo '{field_name}' debe ser un número válido."
                    )
                    return
        elif expected_type == int:
            if field_value is None or field_value == '':
                if required:
                    add_error(
                        record_errors,
                        field_name,
                        ValidationErrorCodes.MISSING_FIELD,
                        f"El campo '{field_name}' es requerido."
                    )
            else:
                try:
                    converted_value = int(field_value)
                    data_storage[field_name] = converted_value
                except (ValueError, TypeError):
                    add_error(
                        record_errors,
                        field_name,
                        ValidationErrorCodes.INVALID_TYPE,
                        f"El campo '{field_name}' debe ser un entero válido."
                    )
                    return
        elif expected_type == str:
            if not isinstance(field_value, str):
                add_error(
                    record_errors,
                    field_name,
                    ValidationErrorCodes.INVALID_TYPE,
                    f"El campo '{field_name}' debe ser una cadena de texto."
                )
                return
            else:
                data_storage[field_name] = field_value.strip()

    result = validate(
        session,
        validation["model"],
        validation["criteria"],
        field_name,
        validation["joins"],
        validation["additional_criteria"],
        validation.get("selected_columns"),
        False
    )
    print('\n')
    logger.warning(f'>>> RESULT: {result}')
    data_storage[field_name] = result

    if result is None and required:
        add_error(
            record_errors,
            field_name,
            ValidationErrorCodes.NOT_FOUND,
            f"No se encontró el valor '{clean_record_value(record.get(field_name))}' para el campo '{field_name}'."
        )

def validate_ri(record, session, record_errors, data_storage):
    logger.critical(f'XX00 - RI Validation triggered!')

    # Ensure 'SERIE' data is available
    if "SERIE" not in data_storage or not data_storage["SERIE"]:
        logger.critical(f'XX01 - ADDING ERROR!')
        add_error(
            record_errors,
            "RI",
            ValidationErrorCodes.NOT_FOUND,
            "El campo 'SERIE' debe ser validado antes de 'RI'."
        )
        return

    logger.error(f'XXX9 - data_storage: {data_storage}')
    # Retrieve 'company_id' from 'SERIE' validationXX00 - SERIE

    serie_result = data_storage["SERIE"][0]  # Get the first result
    logger.critical(f'XX02 - SERIE for RI > {serie_result}!')
    company_id = serie_result.get('company_id', None)
    logger.critical(f'XX03 - company_id {company_id}!')

    if not company_id:
        logger.critical(f'XX04 - NOT company_id!')
        add_error(
            record_errors,
            "RI",
            ValidationErrorCodes.NOT_FOUND,
            "No se pudo obtener 'company_id' desde 'SERIE'."
        )
        return

    # Prepare the validation for 'RI'
    validation = {
        "model": Company,
        "criteria": {
            "ri": (
                operators.eq,
                clean_record_value(record.get("RI"))
            ),
            "company_id": (operators.eq, company_id),
        },
        "joins": [
            (
                SubsidiaryCompanies,
                Company.company_id,
                SubsidiaryCompanies.company_id
            ),
        ],
        "additional_criteria": {
            SubsidiaryCompanies: {
                "subsidiary_id": (
                    operators.eq,
                    "019055d0-7a3c-7972-87f3-b52706b4fc67"
                ),
            },
        },
        "required": True,
        "expected_type": str,
        "update_fields": {"company_id": "company_id"},
    }

    # Perform the validation
    result = validate(
        session,
        validation["model"],
        validation["criteria"],
        "RI",
        validation["joins"],
        validation["additional_criteria"],
        validation.get("selected_columns"),
        False
    )

    # Store the result
    if result:
        data_storage["RI"] = result
    else:
        add_error(
            record_errors,
            "RI",
            ValidationErrorCodes.NOT_FOUND,
            f"No se encontró el valor '{clean_record_value(record.get('RI'))}' para el campo 'RI'."
        )


def validate_serie(record, session, record_errors, data_storage):
    logger.warning(f'>>>>>>>>>>>>>>>>>>AFTER VALIDATE_SERIE>>>>>>>>>>>>>>>>>>>>>>\n\nRECORD{record}\n\nDATA_STORAGE{data_storage}')

    # if field_name == "SERIE":
    SubsidiaryCompanies_alias1 = aliased(SubsidiaryCompanies)
    SubsidiaryCompanies_alias2 = aliased(SubsidiaryCompanies)
    logger.error(f'ALIASES: {SubsidiaryCompanies_alias1},{SubsidiaryCompanies_alias2}  ')
    # else:
    #     SubsidiaryCompanies_alias1 = SubsidiaryCompanies
    #     SubsidiaryCompanies_alias2 = SubsidiaryCompanies



    # if "SERIE" not in data_storage or not data_storage["SERIE"]:
    #     logger.critical(f'0X0X - NO SERIE DATA!')
    #     add_error(
    #         record_errors,
    #         "RI",
    #         ValidationErrorCodes.NOT_FOUND,
    #         "El campo 'SERIE' debe ser validado antes de 'RI'."
    #     )
    #     # return
    # logger.critical(f'XX00 - DATA_STORAGE {data_storage}!')

    # Retrieve 'company_id' from 'SERIE' validation
    serie_result = data_storage["SERIE"]  # Get the first result
    logger.critical(f'XX0X - SERIE RESULT {serie_result}!')
    company_id = serie_result.get('company_id', None)
    logger.critical(f'XX01 - company_id {company_id}!')

    if not company_id:
        logger.critical(f'XX02 - NOT company_id!')
        add_error(
            record_errors,
            "RI",
            ValidationErrorCodes.NOT_FOUND,
            "No se pudo obtener 'company_id' desde 'SERIE'."
        )
        return
    


    validation = {

        "model": CatSeries,
        "criteria": {
            "short_name": (operators.eq, clean_record_value(record.get("SERIE"))),
            "is_electronic": (operators.eq, True),
            "cat_document_type_id": (operators.eq, "019051c3-b390-7e3a-bf88-1eb4b8bd424d"),
            "subsidiary_id": (operators.eq, "019055d0-7a3c-7972-87f3-b52706b4fc67"),
        },
        "joins": [
    # Join with Company
            (
                Company,
                CatSeries.company_id,
                Company.company_id,
            ),
    # Join with SubsidiaryCompanies on two conditions
            (
                SubsidiaryCompanies_alias1,
                CatSeries.subsidiary_id,
                SubsidiaryCompanies_alias1.subsidiary_id,
            ),
            # Join with SubsidiaryCompanies_alias2 on company_id
            (
                SubsidiaryCompanies_alias2,
                Company.company_id,
                                                    SubsidiaryCompanies_alias2.company_id,
            ),
    # Join with ObjectStatus
            (
                ObjectStatus,
                CatSeries.object_status_id,
                ObjectStatus.object_status_id,
            ),
       
        ],
        "additional_criteria": {
            ObjectStatus: {
                "cat_object_id": (operators.eq, "019050f1-d0a3-7f6f-ad49-a7dba45765a4"),
                "cat_status_id": (operators.eq, "01905161-6f94-7e38-98ff-f0d5a55d4c72"),
            },
              Company: {
                "ri": (
                    operators.eq, 
                    clean_record_value(record.get("RI"))
                ),
            },
        },
        "required": True,
        "expected_type": str,
        "update_fields": {
            "cat_serie_id": "cat_serie_id",
            "company_id": "company_id",
        },
    
    }

    # Perform the validation
    result = validate(
        session,
        validation["model"],
        validation["criteria"],
        "SERIE",
        validation["joins"],
        validation["additional_criteria"],
        validation.get("selected_columns"),
        False
    )

    # Store the result
    if result:
        data_storage["SERIE"] = result
    else:
        add_error(
            record_errors,
            "SERIE",
            ValidationErrorCodes.NOT_FOUND,
            f"No se encontró el valor '{clean_record_value(record.get('RI'))}' para el campo 'RI'."
        )




























def batch_validation(session, data, errors):
    counter = 0
    logger.error(f'\n-------------------------------- N E X T --------------------------------\n')
    logger.info(f'0003 - entering batch_validation\n\n data: {data}')
    data_storage_list = []

    if isinstance(data, str):
        logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')

        logger.warning(f'XXXX - isinstance :\n\n data: {data}')

        try:
            data = json.loads(data)
            logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')

            logger.warning(f'0003 - isinstance - batch_validation\n\n data: {data}')

        except json.JSONDecodeError as e:
            # logger.error(f"Error al decodificar JSON: {str(e)}")
            return {
                'errors': [{
                    'ID': None,
                    'errors': {
                        'JSON': {
                            "error": True,
                            "code": ValidationErrorCodes.JSON_INVALID,
                            "message": 'Datos JSON inválidos.'
                        }
                    }
                }],
                'data_storage': []
            }
  
    for record in data:
        counter += 1
        innercounter = 0
        logger.fatal(f'\n\nProcessing record {counter}\n\n')
        record_errors = {}
        record_data_storage = {}
        logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')

        logger.warning(f'0004 -  batch_validation \n for record in data loop, \n\nrecord_data_storage: {record_data_storage} \n\n record: {record}')
        logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')

        logger.info(f"0005 - Procesando  RECORD ID: {record.get('ID')}")

        rfc = record.get("RFC")
        logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')

        logger.info(f"0006 - RFC : {record.get('RFC')}")

        is_rfc_public = rfc == Business_constants.RFC_GENERAL_PUBLIC
        logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')

        logger.warning(f"0007 - IS RFC PUBLIC ? >>>: {is_rfc_public}")

        fields_to_validate = [
            "RFC", "ID","TASA_IVA", "MONEDA", 
            # "RI",
            "TIPOINGRESO", 
             "TIPOFACT",
             "SUBTIPOFACT", "CLASEOPERACION", 
            "CP", 
            "AREA",
            "OBSERVACIONES",
            "CONCEPTO",
            "SOLICITAFACT",
            "USO", 
            "MPAGO", 
            "SERIE",
            "FORMA",
        ]
        logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')

        logger.debug(f'0008 - FIELDS TO VALIDATE {fields_to_validate}')

        for field_name in fields_to_validate:
            innercounter += 1
            logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')

            logger.debug(f'XXXX - VALIDATING FIELDS - Field #{innercounter} - {field_name}\n')

            if field_name == "CONTRATO":
                logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')

                logger.info(f"0008 B) - ES CONTRATO ? >>>: {field_name}")

                continue
            validate_field(field_name, record, session, record_errors, record_data_storage, is_rfc_public)
        
        # logger.info(f'>>>>>>>>>>>>>>>>>>BEFORE VALIDATE_SERIE>>>>>>>>>>>>>>>>>>>>>>\n\nRECORD_DATA_STORAGE{record_data_storage}')
        # validate_serie(record, session, record_errors, record_data_storage)
        # logger.info(f'>>>>>>>>>>>>>>>>>>BEFORE VALIDATE_RI>>>>>>>>>>>>>>>>>>>>>>\n\nRECORD_DATA_STORAGE{record_data_storage}')

        validate_ri(record, session, record_errors, record_data_storage)
        validate_contrato_based_on_cc(record, record_errors, 
                                    #   not 
                                      is_rfc_public)

        validate_field("CONTRATO", record, session, record_errors, record_data_storage, is_rfc_public)

        validate_main_record_fields(record, record_errors)

        validate_invoice_cuenta_terceros(record, record_errors)

        validate_tipocambio(record, record_errors)

        validate_public_general(record, session, record_errors, record_data_storage)

        validate_rfc(record, record_errors, record_data_storage)

        validate_batch_invoice_details(record, record_errors, session, record_data_storage)

        validation_for_cfdis_relationship(record, session, record_errors, record_data_storage)

        validate_customer_address_preference(record, record_errors, record_data_storage, session)

        required_fields = ["ID", "CONTRATO", 
        "TASA_IVA",
         "MONEDA"
        ]
        logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')
        logger.info(f'0010 - required Fields {required_fields}')
        id_present = "ID" in record_data_storage and record_data_storage.get("ID") is not None
        logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')
        logger.info(f'0011 - RECORD DATA STORAGE {record_data_storage} ')
        logger.warning(f'0012 - ID_PRESENT: {id_present}, record_data_storage ')



        if id_present:
            logger.fatal(f'0012 - ID_PRESENT   IS present !')
            required_fields_conditionally = [field for field in required_fields if
                                             not (field == "CONTRATO" and not is_rfc_public)]
            logger.error(f'0013 - required_fields_conditionally {required_fields_conditionally}\n')
            if all(key in record_data_storage for key in required_fields_conditionally):
                id_info = record_data_storage.get('ID')[0] if isinstance(record_data_storage.get('ID'),
                                                                         list) else record_data_storage.get('ID')
                logger.warning(f'0014 - id_info {id_info}\n')
                contrato_info = record_data_storage.get('CONTRATO')[0] if isinstance(
                    record_data_storage.get('CONTRATO'), list) else record_data_storage.get('CONTRATO')
                
                logger.error(f'0015 - contrato_info {contrato_info}\n')

                cost_center_info = record.get('CC')
                logger.critical(f'XXXX - cost_center_info {cost_center_info}\n')

                iva_info = record_data_storage.get('TASA_IVA')[0] if isinstance(record_data_storage.get('TASA_IVA'),
                                                                                list) else record_data_storage.get(
                    'TASA_IVA')
                
                logger.error(f'0016 - IVA INFO {iva_info}\n')

                moneda_info = record_data_storage.get('MONEDA')[0] if isinstance(record_data_storage.get('MONEDA'),
                                                                                 list) else record_data_storage.get(
                    'MONEDA')
                logger.error(f'0017 - MONEDA INFO {moneda_info}\n')

                id_customer_id = id_info.get('customer_id') if id_info else None
                logger.error(f'0018 - ID_CUSTOMER_ID - id_info {id_customer_id}\n')

                contrato_customer_id = contrato_info.get('customer_id') if contrato_info else None
                logger.error(f'0019 - contrato_customer_id - contrato_info {contrato_customer_id}\n')

                contrato_moneda_id = contrato_info.get('cat_moneda_sat_id') if contrato_info else None
                logger.error(f'0020 - contrato_moneda_id - contrato_info {contrato_moneda_id}\n')

                contrato_iva_id = contrato_info.get('cat_tax_id') if contrato_info else None
                logger.error(f'0021 - contrato_iva_id - contrato_info {contrato_iva_id}\n')

                id_iva_info = iva_info.get('cat_tax_id') if iva_info else None

                logger.error(f'0022 - id_iva_info {id_iva_info}\n')

                id_moneda_info = moneda_info.get('cat_moneda_sat_id') if moneda_info else None
                logger.error(f'0023 - id_moneda_info {id_moneda_info}\n')


                if id_customer_id and contrato_customer_id and id_customer_id != contrato_customer_id:
                    logger.error("Error: El 'customer_id' en 'ID' y 'CONTRATO' no coinciden.")
                    add_error(
                        record_errors,
                        'CONTRATO',
                        ValidationErrorCodes.CONTRACT_ID_MISMATCH,
                        "El 'customer_id' en 'ID' no coincide con el 'customer_id' en 'CONTRATO'."
                    )
                    add_error(
                        record_errors,
                        'ID',
                        ValidationErrorCodes.CONTRACT_ID_MISMATCH,
                        "El 'customer_id' en 'ID' no coincide con el 'customer_id' en 'CONTRATO'."
                    )

                if contrato_iva_id and id_iva_info and contrato_iva_id != id_iva_info:
                    logger.error("Error: El 'cat_tax_id' en 'CONTRATO' y 'TASA_IVA' no coinciden.")
                    add_error(
                        record_errors,
                        'TASA_IVA',
                        ValidationErrorCodes.TAX_ID_MISMATCH,
                        "El 'cat_tax_id' en 'CONTRATO' no coincide con el 'cat_tax_id' en 'TASA_IVA'."
                    )
                    add_error(
                        record_errors,
                        'CONTRATO',
                        ValidationErrorCodes.TAX_ID_MISMATCH,
                        "El 'cat_tax_id' en 'CONTRATO' no coincide con el 'cat_tax_id' en 'TASA_IVA'."
                    )

                if contrato_moneda_id and id_moneda_info and contrato_moneda_id != id_moneda_info:
                    logger.error("Error: El 'cat_moneda_sat_id' en 'CONTRATO' y 'MONEDA' no coinciden.")
                    add_error(
                        record_errors,
                        'MONEDA',
                        ValidationErrorCodes.MONEDA_ID_MISMATCH,
                        "El 'cat_moneda_sat_id' en 'CONTRATO' no coincide con el 'cat_moneda_sat_id' en 'MONEDA'."
                    )
                    add_error(
                        record_errors,
                        'CONTRATO',
                        ValidationErrorCodes.MONEDA_ID_MISMATCH,
                        "El 'cat_moneda_sat_id' en 'CONTRATO' no coincide con el 'cat_moneda_sat_id' en 'MONEDA'."
                    )

                if id_info is None:
                    add_error(
                        record_errors,
                        'ID',
                        ValidationErrorCodes.MISSING_FIELD,
                        "El campo 'ID' está ausente o no tiene datos válidos."
                    )
                # REMOVING NOT FROM IS_RFC_PUBLIC ADDED COST_CENTER_INFO
                if  is_rfc_public and contrato_info is None and cost_center_info is None:
                    add_error(
                        record_errors,
                        'CONTRATO',
                        ValidationErrorCodes.MISSING_FIELD,
                        "El campo 'CONTRATO' está ausente o no tiene datos válidos."
                    )
                if iva_info is None:
                    add_error(
                        record_errors,
                        'TASA_IVA',
                        ValidationErrorCodes.MISSING_FIELD,
                        "El campo 'TASA_IVA' está ausente o no tiene datos válidos."
                    )
                if moneda_info is None:
                    add_error(
                        record_errors,
                        'MONEDA',
                        ValidationErrorCodes.MISSING_FIELD,
                        "El campo 'MONEDA' está ausente o no tiene datos válidos."
                    )

            else:
                missing_keys = [key for key in required_fields_conditionally if key not in record_data_storage]

                for key in missing_keys:
                    add_error(
                        record_errors,
                        key,
                        ValidationErrorCodes.MISSING_FIELD,
                        f"Faltan datos para realizar la validación de coincidencia entre 'ID' y '>{key}'."
                    )

                if 'ID' in missing_keys:
                    dependent_fields = [field for field in required_fields_conditionally if field != 'ID']
                    for field in dependent_fields:
                        add_error(
                            record_errors,
                            field,
                            ValidationErrorCodes.DEPENDENCY_MISSING,
                            "No se puede validar este campo porque 'ID' está ausente."
                        )

                logger.warning("Faltan datos para realizar la validación de coincidencia entre 'ID' y algunos campos.")

        else:
            if not is_rfc_public:
                add_error(
                    record_errors,
                    'ID',
                    ValidationErrorCodes.MISSING_FIELD,
                    "El campo 'ID' está ausente o no tiene datos válidos."
                )

                dependent_fields = ["CONTRATO", "TASA_IVA", "MONEDA"]
                for field in dependent_fields:
                    add_error(
                        record_errors,
                        field,
                        ValidationErrorCodes.DEPENDENCY_MISSING,
                        "No se puede validar este campo porque 'ID' está ausente."
                    )

        moneda_present = "MONEDA" in record_data_storage and record_data_storage.get("MONEDA") is not None
        if not moneda_present:
            add_error(
                record_errors,
                'TIPOCAMBIO',
                ValidationErrorCodes.DEPENDENCY_MONEDA_MISSING,
                "No se puede validar 'TIPOCAMBIO' porque 'MONEDA' está ausente."
            )

        rfc_present = "RFC" in record_data_storage and record_data_storage.get("RFC") is not None
        rfc_value = record.get("RFC")
        if rfc_present and rfc_value == Business_constants.RFC_GENERAL_PUBLIC:
            io_year_present = "IO_YEAR" in record and record.get("IO_YEAR")
            io_periodicidad_present = "IO_PERIODICIDAD" in record and record.get("IO_PERIODICIDAD")
            io_month_present = "IO_MONTH" in record and record.get("IO_MONTH")

            if not io_year_present:
                add_error(
                    record_errors,
                    "IO_YEAR",
                    ValidationErrorCodes.DEPENDENCY_RFC_IO_YEAR_MISSING,
                    "No se puede validar 'IO_YEAR' porque 'RFC' está ausente o no es válido."
                )
            if not io_periodicidad_present:
                add_error(
                    record_errors,
                    "IO_PERIODICIDAD",
                    ValidationErrorCodes.DEPENDENCY_RFC_IO_PERIODICIDAD_MISSING,
                    "No se puede validar 'IO_PERIODICIDAD' porque 'RFC' está ausente o no es válido."
                )
            if not io_month_present:
                add_error(
                    record_errors,
                    "IO_MONTH",
                    ValidationErrorCodes.DEPENDENCY_RFC_IO_MONTH_MISSING,
                    "No se puede validar 'IO_MONTH' porque 'RFC' está ausente o no es válido."
                )
        else:
            pass

        uuid_present = "UUID" in record and record.get("UUID")
        tiporelacion_present = "TIPORELACION" in record and record.get("TIPORELACION")
        if uuid_present and not tiporelacion_present:
            add_error(
                record_errors,
                "TIPORELACION",
                ValidationErrorCodes.DEPENDENCY_UUID_TIPORELACION_MISSING,
                "No se puede validar 'TIPORELACION' porque 'UUID' está presente pero 'TIPORELACION' está ausente."
            )
        elif tiporelacion_present and not uuid_present:
            add_error(
                record_errors,
                "UUID",
                ValidationErrorCodes.DEPENDENCY_TIPORELACION_UUID_MISSING,
                "No se puede validar 'UUID' porque 'TIPORELACION' está presente pero 'UUID' está ausente."
            )

        cuenta_terceros_present = any(record.get(field) for field in ["RFC_CA", "RAZON_CA", "REGIMEN_CA", "CP_CA"])
        if cuenta_terceros_present:
            required_cuenta_terceros_fields = ["RFC_CA", "RAZON_CA", "REGIMEN_CA", "CP_CA"]
            for field in required_cuenta_terceros_fields:
                if field not in record or not record.get(field):
                    add_error(
                        record_errors,
                        field,
                        f"DEPENDENCY_CUENTA_TERCEROS_{field}_MISSING",
                        f"No se puede validar '{field}' porque otros campos de Cuenta Terceros están ausentes."
                    )

        if ("RFC" in record_data_storage and record_data_storage["RFC"] and
                "ID" in record_data_storage and record_data_storage.get("ID")):
            rfc_info = record_data_storage.get('RFC')[0] if isinstance(record_data_storage.get('RFC'),
                                                                       list) else record_data_storage.get('RFC')
            id_info = record_data_storage.get('ID')[0] if isinstance(record_data_storage.get('ID'),
                                                                     list) else record_data_storage.get('ID')

            rfc_customer_id = rfc_info.get('customer_id') if rfc_info else None
            id_customer_id = id_info.get('customer_id') if id_info else None

            if rfc_customer_id and id_customer_id and rfc_customer_id != id_customer_id:
                logger.error("Error: El 'customer_id' en 'RFC' y 'ID' no coinciden.")
                add_error(
                    record_errors,
                    'RFC',
                    ValidationErrorCodes.CUSTOMER_ID_MISMATCH_RFC,
                    "El 'customer_id' en 'RFC' no coincide con el 'customer_id' en 'ID'."
                )
                add_error(
                    record_errors,
                    'ID',
                    ValidationErrorCodes.CUSTOMER_ID_MISMATCH_ID,
                    "El 'customer_id' en 'ID' no coincide con el 'customer_id' en 'RFC'."
                )

        validate_observations(record, record_errors)

        validate_solicitafact(record, record_errors)
        if record_errors:
            errors.append({
                'IDx': record.get('ID'),
                'errors': record_errors
            })
        # else:
        #     errors.append({
        #         'IDy': record.get('ID'),
        #         'errors': {},                
        #     })


        data_storage_list.append({
            'IDz': record.get('ID'),
            'data_storage': record_data_storage
        })
        
        logger.error(f"Terminó de procesar el registro - ID: {record.get('ID')}")
        # logger.debug(f"Errores para este registro: {record_errors}")
        logger.info(f"Datos almacenados para este registro : \n RECORD_DATA_STORAGE: {record_data_storage}")

    data_storage_list = clean_data(data_storage_list)
    errors = clean_data(errors)

    logger.critical(f'XXXX- DATA STORAGE LIST: {data_storage_list}')
    return {'errors': errors, 'data_storage': data_storage_list}







