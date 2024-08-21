
import json

from result import Err
from sqlalchemy.sql import operators


from domain.entities.contracts.contracts import Contract
from domain.entities.customers.customer_address_preference import (
    CustomerAddressPreference,
)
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
from domain.utils.constants import ErrorCode
from domain.utils.data_sanitization_utils import sanatize_data


def is_numeric(value):
    try:
        float(value)
        return True
    except ValueError:
        return False

def validation_data(attribute_list, data):
    try:
        for attribute in attribute_list:
            if data.get(attribute) == None:
                return False
    except Exception as e:
        return Err(ErrorCode.ATTRIBUTE_NOT_FOUND)

def validate_cuenta_terceros(data):
    try:
        if (
                data.get("rfc")
                and data.get("name")
                and data.get("cp")
                and data.get("address")
                and data.get("cat_regimenfiscal_sat_id")
        ):
            rfc = data.get("rfc")
            if rfc:
                if len(rfc) in (12, 13):
                    return True
                else:
                    return False
            else:
                return False
        else:
            return False
    except Exception as e:
        return Err(ErrorCode.NOT_VALID_CUENTA_TERCERO)

def validate_invoice_classification(data):
    try:
        if (
                data.cat_invoice_type_id
                and data.cat_invoice_subcategory_id
                and data.cat_invoice_operation_class_id
                and data.cat_payment_invoice_id
        ):
            return True
        else:
            return False
    except Exception as e:
        return Err(ErrorCode.NOT_VALID_CUENTA_TERCERO)

from decimal import Decimal, InvalidOperation
import json

def validate_quantity(record):
    quantity = record.get("quantity")
    if quantity:
        if int(quantity) <= 0:
            record["quantity"] = {
                "error": True,
                "value": quantity,
                "code": "INVALID_QUANTITY"
            }

def validate_price(record):
    price = record.get("unit_price")
    if price:
        if int(price) < 0:
            record["unit_price"] = {
                "error": True,
                "value": price,
                "code": "DISCOUNT_GREATER_THAN_PRICE"
            }

def validate_discount(record):
    discount = record.get("discount")
    price = record.get("unit_price")
    if discount and price:
        try:
            if Decimal(discount) > Decimal(price):
                record["discount"] = {
                    "error": True,
                    "value": discount,
                    "code": "DISCOUNT_GREATER_THAN_PRICE"
                }
        except InvalidOperation:
            record["discount"] = {
                "error": True,
                "value": discount,
                "code": "INVALID_DISCOUNT_VALUE"
            }

def validate_observations(record):
    observations = record.get("observations")
    if observations and len(observations) > 250:
        record["observations_error"] = {
            "error": True,
            "value": observations,
            "code": "OBSERVATIONS_TOO_LONG"
        }

def validate_concept(record):
    concept = record.get("description")
    if concept and len(concept) > 2000:
        record["description_error"] = {
            "error": True,
            "value": concept,
            "code": "OBSERVATIONS_TOO_LONG"
        }

def validate_exchange_rate(record):
    pass

def validate_rfc(record):
    rfc = record.get("rfc")
    if rfc and isinstance(rfc, str):
        rfc_sin_guiones = rfc.replace("-", "")
        if len(rfc_sin_guiones) not in [12, 13]:
            record["rfc_error"] = {
                "error": True,
                "code": "INVALID_RFC_LENGTH"
            }
        else:
            record["rfc"] = rfc_sin_guiones
    elif not isinstance(rfc, str):
        record["rfc_error"] = {
            "error": True,
            "code": "RFC_NOT_STRING"
        }

def validate_product(record, session, errors):
    product_id = record.get("producto_servicio_value")
    if product_id:
        product = validate(
            session,
            CatProductosServiciosSat,
            {"cat_producto_servicio": (operators.eq, product_id)},
            errors,
            "producto_servicio_value",
        )
        if not product:
            record["producto_servicio_value"] = {
                "error": True,
                "value": product_id,
                "code": "PRODUCT_NOT_FOUND"
            }

def clean_record_value(value):
    """ Limpia el valor del record, devolviendo una cadena vacía si encuentra un diccionario con un error. """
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
        "short_name": {
            "model": Customers,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("short_name"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "rfc": {
            "model": CustomerNames,
            "criteria": {"rfc": (operators.eq, clean_record_value(record.get("rfc")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "match_id_rfc": {
            "model": Customers,
            "criteria": {"short_name": (operators.eq, clean_record_value(record.get("short_name","")))},
            "joins": [
                (CustomerNames, CustomerNames.customer_id, Customers.customer_id),
                (
                    CustomerAddressPreference,
                    CustomerAddressPreference.customer_name_id,
                    CustomerNames.customer_name_id,
                ),
            ],
            "additional_criteria": {
                Customers: {"rfc": (operators.eq, clean_record_value(record.get("rfc")))}
            },
            "required": False,
            "update_fields": {
                "customer_name_id": "customer_name_id",
                "customer_id": "customer_id",
                "customer_address_id": "customer_address_id",
            },
            "selected_columns": [
                CustomerNames.customer_name_id,
                CustomerNames.customer_id,
                CustomerAddressPreference.customer_address_id,
            ],
            "distinct_results": True,
            "update_target": "invoice_fixed_data",
        },
        "tax_number": {
            "model": CatTaxes,
            "criteria": {
                "tax_number": (operators.eq, clean_record_value(record.get("tax_number"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "update_fields": {
                "IVA": "tax_percentage",
                "tax_number": "tax_number",
                "tax_value": "tax_number",
                "iva_cat_taxes_id": "cat_tax_id",
            },
        },
        "producto_servicio_value": {
            "model": CatProductosServiciosSat,
            "criteria": {
                "cat_producto_servicio": (
                    operators.eq,
                    clean_record_value(record.get("producto_servicio_value")),
                )
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "update_fields": {
                "cat_producto_servicio_id": "cat_producto_servicio_id",
            },
        },
        "clave_unidad_value": {
            "model": CatClaveunidadSat,
            "criteria": {
                "claveunidad_sat": (operators.eq, clean_record_value(record.get("clave_unidad_value"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            # "update_fields": {
            #     "claveunidad_sat": "claveunidad_sat",
            # },
            "selected_columns": [
                CatClaveunidadSat.claveunidad_sat
            ],
        },
        "moneda_value": {
            "model": CatMonedaSat,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("moneda_value"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "forma_pago_value": {
            "model": CatFormaPagoSat,
            "criteria": {
                "formapago_sat": (operators.eq, clean_record_value(record.get("forma_pago_value"))),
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
        "ri": {
            "model": Company,
            "criteria": {"ri": (operators.eq, clean_record_value(record.get("RI")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "update_fields": {"company_id": "company_id"},
        },
        "CONTRATO": {
            "model": Contract,
            "criteria": {"short_name": (operators.eq, clean_record_value(record.get("CONTRATO")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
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
        "cat_invoice_type_id": {
            "model": CatInvoicingTypes,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("cat_invoice_type_id"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
            "update_fields": {"cat_invoice_type_id": "cat_invoice_type_id"},
        },
        "cat_invoice_subcategory_id": {
            "model": CatInvoiceSubTypes,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("cat_invoice_subcategory_id"))),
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
        "cat_invoice_operation_class_id": {
            "model": CatInvoiceOperationClass,
            "criteria": {
                "short_name": (
                    operators.eq,
                    clean_record_value(record.get("cat_invoice_operation_class_id")),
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
        "cp": {
            "model": CustomerAddress,
            "criteria": {"zip_code": (operators.eq, clean_record_value(record.get("cp")))},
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
                "borough": "borough ",
            },
        },
        "usocfdi_sat": {
            "model": CatUsocfdiSat,
            "criteria": {
                "usocfdi_sat": (operators.eq, clean_record_value(record.get("usocfdi_sat"))),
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
        "metodo_pago_value": {
            "model": CatMetodoPagoSat,
            "criteria": {
                "short_name": (operators.eq, clean_record_value(record.get("metodo_pago_value"))),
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
        # "withheld_iva_cat_taxes_id": {
        #     "model": CatTaxes,
        #     "criteria": {
        #         "tax_number": (operators.eq, clean_record_value(record.get("withheld_iva_cat_taxes_id"))),
        #         "object_status_id": (operators.eq, "fa81c17a-8a85-4329-9b07-3612251ccfbf"),
        #     },
        #     "joins": None,
        #     "additional_criteria": None,
        #     "required": True
        # },
        "UUID": {
            "model": ElectronicPostmark,
            "criteria": {"uuid_postmark": (operators.eq, clean_record_value(record.get("UUID")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "TIPORELACION": {
            "model": CatTiporelacionSat,
            "criteria": {
                "tiporelacion_sat": (operators.eq, clean_record_value(record.get("TIPORELACION"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "TASA_IEPS": {
            "model": CatTaxes,
            "criteria": {
                "tax_number": (operators.eq, clean_record_value(record.get("TASA_IEPS"))),
                "object_status_id": (
                    operators.eq,
                    "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        # "REGIMEN_CA": {
        #     "model": CatRegimenfiscalSat,
        #     "criteria": {
        #         "regimenfiscal_sat": (operators.eq, clean_record_value(record.get("regimen_fiscal_value"))),
        #         "object_status_id": (
        #             operators.eq,
        #             "fa81c17a-8a85-4329-9b07-3612251ccfbf",
        #         ),
        #     },
        #     "joins": None,
        #     "additional_criteria": None,
        #     "required": True,
        # },
        "match_": {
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
        if field_name == "tax_number":
            print("de,p")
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

    for record in data["invoice"]:
        record_errors = {}
        updates = []

        for field_name in record:
            if field_name == "invoice_fixed_data":
                for sub_field_name in record["invoice_fixed_data"]:
                    validate_field(
                        sub_field_name,
                        record["invoice_fixed_data"],
                        session,
                        record_errors,
                        record["invoice_fixed_data"],
                    )
            elif field_name == "invoice_details":
                for detail in record["invoice_details"]:
                    detail_errors = {}
                    for sub_field_name in detail:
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
            elif field_name == "invoice_classification":
                for sub_field_name in record["invoice_classification"]:
                    validate_field(
                        sub_field_name,
                        record["invoice_classification"],
                        session,
                        record_errors,
                        record["invoice_classification"],
                    )
            else:
                validate_field(field_name, record, session, record_errors, record)

        # Validaciones adicionales
        validate_field(
            "match_id_rfc", record["invoice_fixed_data"], session, record_errors, record
        )
        validate_field("ri", record, session, record_errors, record)
        validate_rfc(record["invoice_fixed_data"])
        validate_observations(record)
        validate_exchange_rate(record)

        if record_errors:
            updates.append((record, record_errors))

        for target_record, record_errors in updates:
            for key, value in record_errors.items():
                target_record[key] = value

        errors.append(record)

    return errors
