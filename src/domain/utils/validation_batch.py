from sqlalchemy.sql import operators

from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoice_operation_class import (
    CatInvoiceOperationClass,
)
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.catalogs.cat_productos_servicios_sat import (
    CatProductosServiciosSat,
)
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_tiporelacion_sat import CatTiporelacionSat
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.entities.companies.company import Company
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customers import Customers
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entity_config import MODEL_MAP
from domain.repositories.base_repository import BaseRepository, criteria_with_operators
from domain.utils.business_constants import Business_constants
from domain.utils.constants import ErrorCode
from domain.utils.data_sanitization_utils import sanatize_data

from decimal import Decimal, InvalidOperation
import json

def validate_public_general(record, session, errors):
    rfc = record.get("RFC")
    if rfc == Business_constants.RFC_GENERAL_PUBLIC:
        validate_field("IO_YEAR", record, session, errors, record)
        validate_field("IO_PERIODICIDAD", record, session, errors, record)
        validate_field("IO_MONTH", record, session, errors, record)
    else:
        record["IO_YEAR"] = ""
        record["IO_PERIODICIDAD"] = ""
        record["IO_MONTH"] = ""

def validate_quantity(record):
    quantity = record.get("CANTIDAD")
    if quantity:
        if int(quantity) <= 0:
            record["CANTIDAD"] = {
                "error": True,
                "value": quantity,
                "code": "INVALID_QUANTITY"
            }

def validate_price(record):
    price = record.get("PRECIOUNITARIO")
    if price:
        if int(price) < 0:
            record["PRECIOUNITARIO"] = {
                "error": True,
                "value": price,
                "code": "DISCOUNT_GREATER_THAN_PRICE"
            }

def validate_discount(record):
    discount = record.get("DESCUENTO")
    price = record.get("PRECIOUNITARIO")
    if discount and price:
        try:
            if Decimal(discount) > Decimal(price):
                record["DESCUENTO"] = {
                    "error": True,
                    "value": discount,
                    "code": "DISCOUNT_GREATER_THAN_PRICE"
                }
        except InvalidOperation:
            record["DESCUENTO"] = {
                "error": True,
                "value": discount,
                "code": "INVALID_DISCOUNT_VALUE"
            }

def validate_observations(record):
    observations = record.get("OBSERVACIONES")
    if observations and len(observations) > 250:
        record["OBSERVACIONES"] = {
            "error": True,
            "value": observations,
            "code": "OBSERVATIONS_TOO_LONG"
        }

def validate_concept(record):
    concept = record.get("CONCEPTO")
    if concept and len(concept) > 2000:
        record["CONCEPTO"] = {
            "error": True,
            "value": concept,
            "code": "OBSERVATIONS_TOO_LONG"
        }

def validate_exchange_rate(record):
    pass

def validate_rfc(record):
    rfc = record.get("RFC")
    if rfc and isinstance(rfc, str):
        rfc_sin_guiones = rfc.replace("-", "")
        if len(rfc_sin_guiones) not in [12, 13]:
            record["RFC"] = {
                "error": True,
                "code": "INVALID_RFC_LENGTH"
            }
        else:
            record["RFC"] = rfc_sin_guiones
    elif not isinstance(rfc, str):
        record["RFC"] = {
            "error": True,
            "code": "RFC_NOT_STRING"
        }

def validate_product(record, session, errors):
    product_id = record.get("PRODUCTO")
    if product_id:
        product = validate(
            session,
            CatProductosServiciosSat,
            {"cat_producto_servicio": (operators.eq, product_id)},
            errors,
            "PRODUCTO",
        )
        if not product:
            record["PRODUCTO"] = {
                "error": True,
                "value": product_id,
                "code": "PRODUCT_NOT_FOUND"
            }

def clean_record_value(value):
    if isinstance(value, dict) and value.get('error'):
        return ""
    return value

def validate(
        session,
        model,
        criteria,
        errors,
        data_key: str,
        joins=None,
        additional_criteria=None,
        selected_columns=None,
        distinct_results=False,
):
    filters = criteria_with_operators(model, criteria)
    if not filters:
        errors[data_key] = {"error": True, "code": "DATA_NOT_FOUND"}
        return None

    repository = BaseRepository(model, session)
    result = repository.find_by_with_joins(
        filters, joins, additional_criteria, selected_columns, distinct_results
    )

    if not result:
        errors[data_key] = {"error": True, "code": "DATA_NOT_FOUND"}
        return None

    result = sanatize_data(result)
    return result

def validate_field(field_name, record, session, errors, data):
    field_validations = {
        "RFC": {
            "model": CustomerNames,
            "criteria": {"rfc": (operators.eq, clean_record_value(record.get("RFC")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "ID": {
            "model": Customers,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("ID"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "TASA_IVA": {
            "model": CatTaxes,
            "criteria": {
                "tax_number": (operators.eq, clean_record_value(record.get("TASA_IVA"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "MONEDA": {
            "model": CatMonedaSat,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("MONEDA"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "FORMA": {
            "model": CatFormaPagoSat,
            "criteria": {
                "formapago_sat": (operators.eq, clean_record_value(record.get("FORMA"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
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
            "update_fields": {"company_id": "company_id"},
        },
        "TIPOINGRESO": {
            "model": CatPaymentInvoice,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("TIPOINGRESO"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "TIPOFACT": {
            "model": CatInvoicingTypes,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("TIPOFACT"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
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
        },
        "SUBTIPOFACT": {
            "model": CatInvoiceSubTypes,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("SUBTIPOFACT"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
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
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "update_fields": {
                "cat_invoice_operation_class_id": "cat_invoice_operation_class_id"
            },
        },
        "CP": {
            "model": CustomerAddress,
            "criteria": {"zip_code": (operators.eq, clean_record_value(record.get("CP")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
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
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "update_fields": {"cat_usocfdi_sat_id": "cat_usocfdi_sat_id"},
        },
        "MPAGO": {
            "model": CatMetodoPagoSat,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("MPAGO"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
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
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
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
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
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
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "selected_columns": [
                CatRegimenfiscalSat.regimenfiscal_sat,

            ],
        },
        # "IO_YEAR": {
        #     "model": ,
        #     "criteria": {"year_field": (operators.eq, clean_record_value(record.get("IO_YEAR")))},
        #     "joins": None,
        #     "additional_criteria": None,
        #     "required": True,
        # },
        # "IO_PERIODICIDAD": {
        #     "model":
        #     "criteria": {"periodicity_field": (operators.eq, clean_record_value(record.get("IO_PERIODICIDAD")))},
        #     "joins": None,
        #     "additional_criteria": None,
        #     "required": True,
        # },
        # "IO_MONTH": {
        #     "model":
        #     "criteria": {"month_field": (operators.eq, clean_record_value(record.get("IO_MONTH")))},
        #     "joins": None,
        #     "additional_criteria": None,
        #     "required": True,
        # },
    }

    validation = field_validations.get(field_name)
    if not validation:
        return

    result = validate(
        session,
        validation["model"],
        validation["criteria"],
        errors,
        field_name,
        validation["joins"],
        validation["additional_criteria"],
        validation.get("selected_columns"),
        validation.get("distinct_results"),
    )

    if result is not None:
        update_target = validation.get("update_target", None)
        if "update_fields" in validation:
            for res in result:
                for json_field, result_field in validation["update_fields"].items():
                    if result_field in res:
                        if update_target:
                            data[update_target][json_field] = str(res[result_field])
                        else:
                            data[json_field] = str(res[result_field])

def batch_validation(session, data, errors):
    if isinstance(data, str):
        data = json.loads(data)

    for record in data:
        record_errors = {}
        updates = []

        validate_public_general(record, session, record_errors)

        for field_name in list(record.keys()):
            if field_name == "BatchInvoiceDetailData":
                for detail in record["BatchInvoiceDetailData"]:
                    detail_errors = {}
                    for sub_field_name in list(detail.keys()):
                        validate_field(
                            sub_field_name,
                            detail,
                            session,
                            detail_errors,
                            detail,
                        )
                    validate_quantity(detail)
                    validate_price(detail)
                    validate_discount(detail)
                    validate_concept(detail)
                    validate_product(detail, session, detail_errors)

                    if detail_errors:
                        updates.append((detail, detail_errors))
            else:
                validate_field(field_name, record, session, record_errors, record)

        validate_rfc(record)
        validate_observations(record)
        validate_exchange_rate(record)

        if record_errors:
            updates.append((record, record_errors))

        for target_record, record_errors in updates:
            for key, value in record_errors.items():
                target_record[key] = value

        errors.append(record)

    return errors
