import json
import re
from decimal import Decimal, InvalidOperation
import logging

from sqlalchemy.sql import operators

from domain.entities.customers.customer_address_preference import CustomerAddressPreference
from application.actions.invoice.invoice import validate_balance_contract
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_documents_type import CatDocumentsType
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass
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
from domain.repositories.base_repository import BaseRepository, criteria_with_operators
from domain.utils.business_constants import Business_constants
from domain.utils.constants import ErrorCode
from domain.utils.data_sanitization_utils import sanatize_data
from domain.utils.validation_data import is_numeric
from infrastructure.session_manager import SessionManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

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

    @classmethod
    def get_specific_code(cls, base_code, field_name):
        return f"{base_code}_{field_name.upper()}"


def add_error(record_errors, field, code, message):
    specific_code = f"{code}_{field.upper()}"
    record_errors[field] = {
        "error": True,
        "code": specific_code,
        "message": message
    }

def validate_customer_address_preference(record, record_errors, data_storage, session):
    """
    Valida que exista una entrada en customer_address_preference para el customer_name_id dado.
    """
    customer = data_storage.get('ID')
    customer_names = data_storage.get('RFC')

    if not customer or not customer_names:
        return

    customer_id = customer[0].get('customer_id') if isinstance(customer, list) else customer.get('customer_id')
    if not customer_id:
        add_error(
            record_errors,
            'ID',
            ValidationErrorCodes.MISSING_FIELD,
            "No se pudo obtener 'customer_id' del campo 'ID'."
        )
        return

    customer_name_id = customer_names[0].get('customer_name_id') if isinstance(customer_names, list) else customer_names.get('customer_name_id')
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

    if moneda == 'MXN':
        if tipocambio != '1':
            add_error(
                record_errors,
                'TIPOCAMBIO',
                "TIPOCAMBIO_MUST_BE_ONE_FOR_MXN",
                "TIPOCAMBIO debe ser 1 cuando MONEDA es MXN."
            )
    else:
        if tipocambio is None or tipocambio == '':
            add_error(
                record_errors,
                'TIPOCAMBIO',
                "TIPOCAMBIO_REQUIRED_FOR_NON_MXN",
                "TIPOCAMBIO es requerido cuando MONEDA no es MXN."
            )
        else:
            try:
                tipocambio_float = float(tipocambio)
                if tipocambio_float <= 0:
                    add_error(
                        record_errors,
                        'TIPOCAMBIO',
                        "TIPOCAMBIO_REQUIRED_FOR_NON_MXN",
                        "TIPOCAMBIO debe ser mayor que 0 cuando MONEDA no es MXN."
                    )
            except ValueError:
                add_error(
                    record_errors,
                    'TIPOCAMBIO',
                    "TIPOCAMBIO_MUST_BE_NUMERIC",
                    "TIPOCAMBIO debe ser un valor numérico."
                )

def validate_contrato_based_on_cc(record, record_errors):
    cc = record.get('CC')
    contrato = record.get('CONTRATO')

    if not cc or cc.strip() == '':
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
    if "ID" not in data_storage or not data_storage["ID"]:
        add_error(
            record_errors,
            "RFC",
            "RFC_VALIDATION_DEPENDENCY_FAILED",
            "La validación de RFC falló porque 'ID' está ausente o es inválido."
        )
        return

    rfc = record.get("RFC")
    if rfc and isinstance(rfc, str):
        rfc_cleaned = rfc.replace("-", "").strip()
        rfc_regex = re.compile(r'^(?:[A-ZÑ&]{3}|[A-ZÑ&]{4})\d{6}(?:[0-9A-Z]{3})$')

        if not rfc_regex.match(rfc_cleaned):
            add_error(
                record_errors,
                "RFC",
                "INVALID_RFC_FORMAT",
                "El formato de RFC es inválido."
            )
        else:
            record["RFC"] = rfc_cleaned
    else:
        add_error(
            record_errors,
            "RFC",
            "RFC_NOT_STRING",
            "RFC debe ser una cadena de texto."
        )

import re

def validate_public_general(record, session, record_errors, data_storage):
    rfc = record.get('RFC')

    # Caso 1: RFC es público en general
    if rfc == Business_constants.RFC_GENERAL_PUBLIC:
        io_year = record.get('IO_YEAR')
        # Validar que IO_YEAR sea un año válido
        if isinstance(io_year, str) and re.fullmatch(r'\d{4}', io_year):
            pass
        else:
            add_error(
                record_errors,
                "IO_YEAR",
                "INVALID_IO_YEAR",
                "IO_YEAR debe ser un año de 4 dígitos."
            )

        # Validar IO_PERIODICIDAD y IO_MONTH
        validate_field("IO_PERIODICIDAD", record, session, record_errors, data_storage)
        validate_field("IO_MONTH", record, session, record_errors, data_storage)

    # Caso 2: RFC no es público en general
    else:
        # Validar que IO_YEAR, IO_PERIODICIDAD y IO_MONTH no estén presentes
        if record.get('IO_YEAR'):
            add_error(
                record_errors,
                "IO_YEAR",
                "INVALID_IO_YEAR",
                "IO_YEAR no puede estar presente si RFC no es público en general."
            )
        if record.get('IO_PERIODICIDAD'):
            add_error(
                record_errors,
                "IO_PERIODICIDAD",
                "INVALID_IO_PERIODICIDAD",
                "IO_PERIODICIDAD no puede estar presente si RFC no es público en general."
            )
        if record.get('IO_MONTH'):
            add_error(
                record_errors,
                "IO_MONTH",
                "INVALID_IO_MONTH",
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
            "TIPORELACION_REQUIRED",
            "TIPORELACION es requerido cuando se proporciona UUID."
        )
        return

    if tiporelacion_sat and not uuid_postmark:
        add_error(
            record_errors,
            "UUID",
            "UUID_REQUIRED",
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
                    "UUID_NOT_FOUND",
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
                        "INVOICE_NOT_FOUND",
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
                            "CUSTOMER_NOT_FOUND",
                            "El cliente asociado con la factura no fue encontrado."
                        )
                    else:
                        data_storage["CUSTOMERS"] = customer_result
                        logger.info(f"Customer result: {customer_result}")

    except Exception as e:
        add_error(
            record_errors,
            "UUID",
            "UUID_VALIDATION_ERROR",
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
                    "TIPORELACION_NOT_FOUND",
                    f"TIPORELACION '{tiporelacion_sat}' no fue encontrado."
                )

    except Exception as e:
        add_error(
            record_errors,
            "TIPORELACION",
            "TIPORELACION_VALIDATION_ERROR",
            f"Ocurrió un error durante la validación de TIPORELACION: {str(e)}"
        )

def validate_main_record_fields(record, record_errors):
    fields_to_validate = [
        "RFC", "ID", "TASA_IVA", "MONEDA", "RI", "TIPOINGRESO", "TIPOFACT",
        "SUBTIPOFACT", "CLASEOPERACION", "CP", "USO", "MPAGO", "SERIE",
        "OBSERVACIONES", "FORMA", "AREA", "SOLICITAFACT", "CONTRATO"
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
            "OBSERVATIONS_TOO_LONG",
            "OBSERVACIONES no puede exceder 250 caracteres."
        )

def validate_batch_invoice_details(record, record_errors, session, data_storage):
    detail_fields_to_validate = ["CANTIDAD", "PRECIOUNITARIO", "DESCUENTO", "PRODUCTO", "MEDIDA"]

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
        data_storage['BatchInvoiceDetailData'] = []  # Almacenar vacío si falta
    else:
        subtotal_calculado = 0.0
        details_data = []
        for idx, detail in enumerate(record['BatchInvoiceDetailData']):
            detail_errors = {}
            detail_data = {}
            cantidad = detail.get("CANTIDAD")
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
                            "INVALID_CANTIDAD",
                            "CANTIDAD debe ser mayor que 0."
                        )
                    else:
                        detail_data["CANTIDAD"] = cantidad
                except (ValueError, TypeError):
                    add_error(
                        detail_errors,
                        "CANTIDAD",
                        "INVALID_CANTIDAD_TYPE",
                        "CANTIDAD debe ser un número válido."
                    )

            precio_unitario = detail.get("PRECIOUNITARIO")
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
                            "INVALID_PRECIOUNITARIO",
                            "PRECIOUNITARIO no puede ser negativo."
                        )
                    else:
                        detail_data["PRECIOUNITARIO"] = precio_unitario
                except (ValueError, TypeError):
                    add_error(
                        detail_errors,
                        "PRECIOUNITARIO",
                        "INVALID_PRECIOUNITARIO_TYPE",
                        "PRECIOUNITARIO debe ser un número válido."
                    )

            descuento = detail.get("DESCUENTO")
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
                            "INVALID_DESCUENTO",
                            "DESCUENTO no puede ser negativo."
                        )
                    else:
                        detail_data["DESCUENTO"] = descuento
                except (ValueError, TypeError):
                    add_error(
                        detail_errors,
                        "DESCUENTO",
                        "INVALID_DESCUENTO_TYPE",
                        "DESCUENTO debe ser un número válido."
                    )

            producto = detail.get("PRODUCTO")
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
                    detail_data['subtotal_detalle'] = subtotal_detalle  # Almacenar subtotal del detalle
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

        logger.info(f"Subtotal total calculado: {subtotal_calculado}")
        data_storage['BatchInvoiceDetailData'] = details_data

        try:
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
                            "INSUFFICIENT_CONTRACT_BALANCE",
                            f"El contrato '{record['CONTRATO']}' no tiene saldo suficiente."
                        )
            else:
                add_error(
                    record_errors,
                    'CONTRATO',
                    "CONTRACT_NOT_FOUND",
                    "El contrato no se encontró en data_storage."
                )
        except Exception as e:
            add_error(
                record_errors,
                'CONTRATO',
                "CONTRACT_VALIDATION_FAILED",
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
                "MEASURE_NOT_FOUND",
                f"El valor '{medida_id}' para el campo 'MEDIDA' no fue encontrado."
            )
            return False
        return True
    return False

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

def validate_discount(detail, errors):
    discount = detail.get("DESCUENTO")
    price = detail.get("PRECIOUNITARIO")

    if isinstance(discount, dict):
        return

    if discount:
        if price and not isinstance(price, dict) and is_numeric(price):
            try:
                if Decimal(discount) > Decimal(price):
                    add_error(
                        errors,
                        "DESCUENTO",
                        ValidationErrorCodes.DISCOUNT_GREATER_THAN_PRICE,
                        "DESCUENTO no puede ser mayor que PRECIOUNITARIO."
                    )
            except InvalidOperation:
                add_error(
                    errors,
                    "DESCUENTO",
                    "INVALID_DESCUENTO_VALUE",
                    "DESCUENTO debe ser un número decimal válido."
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
                "PRODUCT_NOT_FOUND",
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

def validate_field(field_name, record, session, record_errors, data_storage={}):
    field_validations = {
        "RFC": {
            "model": CustomerNames,
            "criteria": {"rfc": (operators.eq, clean_record_value(record.get("RFC")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
        },
        "ID": {
            "model": Customers,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("ID"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4fed-7080-aeee-9c71a939f69a",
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
        "RI": {
            "model": Company,
            "criteria": {"ri": (operators.eq, clean_record_value(record.get("RI")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "expected_type": str,
            "update_fields": {"company_id": "company_id"},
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
            "required": True,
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
    if not validation:
        logger.warning(f"No hay reglas de validación definidas para el campo '{field_name}'. Se omitirá.")
        return

    expected_type = validation.get("expected_type")
    field_value = record.get(field_name)

    if expected_type:
        if expected_type == float:
            if field_value is None or field_value == '':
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
                        "INVALID_TYPE",
                        f"El campo '{field_name}' debe ser un número válido."
                    )
                    return
        elif expected_type == int:
            if field_value is None or field_value == '':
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
                        "INVALID_TYPE",
                        f"El campo '{field_name}' debe ser un entero válido."
                    )
                    return
        elif expected_type == str:
            if not isinstance(field_value, str):
                add_error(
                    record_errors,
                    field_name,
                    "INVALID_TYPE",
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

    data_storage[field_name] = result

    if result is None:
        add_error(
            record_errors,
            field_name,
            ValidationErrorCodes.NOT_FOUND,
            f"No se encontró el valor '{clean_record_value(record.get(field_name))}' para el campo '{field_name}'."
        )

def batch_validation(session, data, errors):
    data_storage_list = []

    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError as e:
            logger.error(f"Error al decodificar JSON: {str(e)}")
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
        record_errors = {}
        record_data_storage = {}

        logger.info(f"Procesando registro: {record.get('ID')}")

        fields_to_validate = [
            "RFC", "ID", "TASA_IVA", "MONEDA", "RI", "TIPOINGRESO", "TIPOFACT",
            "SUBTIPOFACT", "CLASEOPERACION", "CP", "USO", "MPAGO", "SERIE",
            "FORMA", "CONTRATO"
        ]
        for field_name in fields_to_validate:
            validate_field(field_name, record, session, record_errors, record_data_storage)

        validate_main_record_fields(record, record_errors)

        validate_invoice_cuenta_terceros(record, record_errors)

        validate_contrato_based_on_cc(record, record_errors)

        validate_tipocambio(record, record_errors)

        validate_public_general(record, session, record_errors, record_data_storage)

        validate_rfc(record, record_errors, record_data_storage)

        validate_batch_invoice_details(record, record_errors, session, record_data_storage)

        validation_for_cfdis_relationship(record, session, record_errors, record_data_storage)

        validate_customer_address_preference(record, record_errors, record_data_storage, session)

        required_fields = ["ID", "CONTRATO", "TASA_IVA", "MONEDA"]
        id_present = "ID" in record_data_storage and record_data_storage.get("ID") is not None

        if id_present:
            if all(key in record_data_storage for key in required_fields):
                id_info = record_data_storage.get('ID')[0] if isinstance(record_data_storage.get('ID'), list) else record_data_storage.get('ID')
                contrato_info = record_data_storage.get('CONTRATO')[0] if isinstance(record_data_storage.get('CONTRATO'), list) else record_data_storage.get('CONTRATO')
                iva_info = record_data_storage.get('TASA_IVA')[0] if isinstance(record_data_storage.get('TASA_IVA'), list) else record_data_storage.get('TASA_IVA')
                moneda_info = record_data_storage.get('MONEDA')[0] if isinstance(record_data_storage.get('MONEDA'), list) else record_data_storage.get('MONEDA')

                id_customer_id = id_info.get('customer_id') if id_info else None
                contrato_customer_id = contrato_info.get('customer_id') if contrato_info else None
                contrato_moneda_id = contrato_info.get('cat_moneda_sat_id') if contrato_info else None
                contrato_iva_id = contrato_info.get('cat_tax_id') if contrato_info else None

                id_iva_info = iva_info.get('cat_tax_id') if iva_info else None
                id_moneda_info = moneda_info.get('cat_moneda_sat_id') if moneda_info else None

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
                if contrato_info is None:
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
                missing_keys = [key for key in required_fields if key not in record_data_storage]

                for key in missing_keys:
                    add_error(
                        record_errors,
                        key,
                        ValidationErrorCodes.MISSING_FIELD,
                        f"Faltan datos para realizar la validación de coincidencia entre 'ID' y '{key}'."
                    )

                if 'ID' in missing_keys:
                    dependent_fields = [field for field in required_fields if field != 'ID']
                    for field in dependent_fields:
                        add_error(
                            record_errors,
                            field,
                            ValidationErrorCodes.DEPENDENCY_MISSING,
                            "No se puede validar este campo porque 'ID' está ausente."
                        )

                logger.warning("Faltan datos para realizar la validación de coincidencia entre 'ID' y algunos campos.")

        else:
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
                "DEPENDENCY_MONEDA_MISSING",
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
                    "DEPENDENCY_RFC_IO_YEAR_MISSING",
                    "No se puede validar 'IO_YEAR' porque 'RFC' está ausente o no es válido."
                )
            if not io_periodicidad_present:
                add_error(
                    record_errors,
                    "IO_PERIODICIDAD",
                    "DEPENDENCY_RFC_IO_PERIODICIDAD_MISSING",
                    "No se puede validar 'IO_PERIODICIDAD' porque 'RFC' está ausente o no es válido."
                )
            if not io_month_present:
                add_error(
                    record_errors,
                    "IO_MONTH",
                    "DEPENDENCY_RFC_IO_MONTH_MISSING",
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
                "DEPENDENCY_UUID_TIPORELACION_MISSING",
                "No se puede validar 'TIPORELACION' porque 'UUID' está presente pero 'TIPORELACION' está ausente."
            )
        elif tiporelacion_present and not uuid_present:
            add_error(
                record_errors,
                "UUID",
                "DEPENDENCY_TIPORELACION_UUID_MISSING",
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
                "ID" in record_data_storage and record_data_storage["ID"]):
            rfc_info = record_data_storage.get('RFC')[0] if isinstance(record_data_storage.get('RFC'), list) else record_data_storage.get('RFC')
            id_info = record_data_storage.get('ID')[0] if isinstance(record_data_storage.get('ID'), list) else record_data_storage.get('ID')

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

        if record_errors:
            errors.append({
                'ID': record.get('ID'),
                'errors': record_errors
            })
        else:
            errors.append({
                'ID': record.get('ID'),
                'errors': {}
            })

        data_storage_list.append({
            'ID': record.get('ID'),
            'data_storage': record_data_storage
        })

        logger.info(f"Terminó de procesar el registro: {record.get('ID')}")
        logger.debug(f"Errores para este registro: {record_errors}")
        logger.debug(f"Datos almacenados para este registro: {record_data_storage}")

    return {'errors': errors, 'data_storage': data_storage_list}

