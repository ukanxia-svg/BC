import json
from decimal import Decimal, InvalidOperation
import re

from sqlalchemy.sql import operators

from application.actions.invoice.invoice import validate_balance_contract
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_documents_type import CatDocumentsType
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoice_operation_class import (
    CatInvoiceOperationClass,
)
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_meses_sat import CatMesesSat
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.catalogs.cat_periodicidad_sat import CatPeriodicidadSat
from domain.entities.catalogs.cat_productos_servicios_sat import (
    CatProductosServiciosSat,
)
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


def validate_main_record_fields(record, errors):
    fields_to_validate = [
        "RFC", "ID", "TASA_IVA", "MONEDA", "RI", "TIPOINGRESO", "TIPOFACT",
        "SUBTIPOFACT", "CLASEOPERACION", "CP", "USO", "MPAGO", "SERIE",
        "OBSERVACIONES", "FORMA", "AREA", "SOLICITAFACT", "CONTRATO"
    ]

    for field in fields_to_validate:
        if field not in record or not record[field]:
            errors[field] = {
                "error": True,
                "code": f"MISSING_{field}"
            }


def validate_invoice_cuenta_terceros(record, errors):
    required_cuenta_terceros_fields = ["RFC_CA", "RAZON_CA", "REGIMEN_CA", "CP_CA"]

    has_any_cuenta_terceros_field = any(record.get(field) for field in required_cuenta_terceros_fields)

    if has_any_cuenta_terceros_field:
        for field in required_cuenta_terceros_fields:
            if not record.get(field):
                errors[field] = {
                    "error": True,
                    "code": f"MISSING_{field}"
                }


def validate_batch_invoice_details(record, errors, sm):
    detail_fields_to_validate = ["CANTIDAD", "PRECIOUNITARIO", "DESCUENTO", "PRODUCTO", "MEDIDA"]

    if 'BatchInvoiceDetailData' not in record or not isinstance(record['BatchInvoiceDetailData'], list):
        errors['BatchInvoiceDetailData'] = []
        missing_detail_errors = {field: {"error": True, "code": f"MISSING_{field}"} for field in
                                 detail_fields_to_validate}
        errors['BatchInvoiceDetailData'].append(missing_detail_errors)
    else:
        subtotal_calculado = 0.0
        for detail in record['BatchInvoiceDetailData']:
            detail_errors = {}
            for field in detail_fields_to_validate:
                if field not in detail or not detail[field]:
                    detail_errors[field] = {
                        "error": True,
                        "code": f"MISSING_{field}"
                    }

            cantidad = float(detail.get("CANTIDAD", 0))
            precio_unitario = float(detail.get("PRECIOUNITARIO", 0))
            descuento = float(detail.get("DESCUENTO", 0))
            subtotal_detalle = (cantidad * precio_unitario) - descuento
            subtotal_calculado += subtotal_detalle

            print(f"Subtotal del detalle con ID {detail.get('invoice_detail_id', 'N/A')}: {subtotal_detalle}")

            if detail_errors:
                if 'BatchInvoiceDetailData' not in errors:
                    errors['BatchInvoiceDetailData'] = []
                errors['BatchInvoiceDetailData'].append(detail_errors)

        print(f"Subtotal total calculado: {subtotal_calculado}")
        try:
            with SessionManager() as session_manager:
                available_to_bill, failed_contract_name = validate_balance_contract(
                    record['CONTRATO'], subtotal_calculado, session_manager, 'short_name'
                )
                print(available_to_bill, failed_contract_name)
                if not available_to_bill:
                    errors['CONTRATO'] = {
                        "error": True,
                        "code": "INSUFFICIENT_CONTRACT_BALANCE"
                    }
        except Exception as e:
            errors['CONTRATO'] = {
                "error": True,
                "code": "CONTRACT_VALIDATION_FAILED",
                "message": str(e)
            }


def validate_contrato_based_on_cc(record, errors):
    cc = record.get('CC')
    contrato = record.get('CONTRATO')

    if not cc or cc.strip() == '':

        if not contrato or contrato.strip() == '':
            errors['CONTRATO'] = {
                "error": True,
                "code": "CONTRATO_REQUIRED"
            }
    else:
        if not contrato or contrato.strip() == '':
            record.pop('CONTRATO', None)


def validate_tipocambio(record, errors):
    moneda = record.get('MONEDA')
    tipocambio = record.get('TIPOCAMBIO')

    if moneda == 'MXN':
        if tipocambio != '1':
            errors['TIPOCAMBIO'] = {
                "error": True,
                "code": "TIPOCAMBIO_MUST_BE_ONE_FOR_MXN"
            }
    else:
        try:
            if not tipocambio or float(tipocambio) <= 0:
                errors['TIPOCAMBIO'] = {
                    "error": True,
                    "code": "TIPOCAMBIO_REQUIRED_FOR_NON_MXN"
                }
        except ValueError:
            errors['TIPOCAMBIO'] = {
                "error": True,
                "code": "TIPOCAMBIO_MUST_BE_NUMERIC"
            }


def validate_public_general(record, session, errors):
    rfc = record.get('RFC')
    if rfc == Business_constants.RFC_GENERAL_PUBLIC:
        io_year = record.get('IO_YEAR')
        if isinstance(io_year, str) and re.fullmatch(r'\d{4}', io_year):
            pass
        else:
            errors["IO_YEAR"] = {
                "error": True,
                "code": "INVALID_IO_YEAR"
            }
        validate_field("IO_PERIODICIDAD", record, session, errors, record)
        validate_field("IO_MONTH", record, session, errors, record)
    else:
        record["IO_YEAR"] = ""
        record["IO_PERIODICIDAD"] = ""
        record["IO_MONTH"] = ""


def validate_quantity(record):
    quantity = record.get("CANTIDAD")
    if quantity:
        if not is_numeric(quantity):
            record["CANTIDAD"] = {
                "error": True,
                "code": "INVALID_QUANTITY_TYPE"
            }
        elif int(quantity) <= 0:
            record["CANTIDAD"] = {
                "error": True,
                "code": "INVALID_QUANTITY"
            }


def validate_price(record):
    price = record.get("PRECIOUNITARIO")
    if price:
        if not is_numeric(price):
            record["PRECIOUNITARIO"] = {
                "error": True,
                "code": "INVALID_PRICE_TYPE"
            }
        elif int(price) < 0:
            record["PRECIOUNITARIO"] = {
                "error": True,
                "code": "INVALID_PRICE"
            }


def validate_discount(record):
    discount = record.get("DESCUENTO")
    price = record.get("PRECIOUNITARIO")

    if isinstance(discount, dict):
        return

    if discount:
        if price and not isinstance(price, dict) and is_numeric(price):
            try:
                if Decimal(discount) > Decimal(price):
                    record["DESCUENTO"] = {
                        "error": True,
                        "code": "DISCOUNT_GREATER_THAN_PRICE"
                    }
            except InvalidOperation:
                record["DESCUENTO"] = {
                    "error": True,
                    "code": "INVALID_DISCOUNT_VALUE"
                }


def validate_observations(record):
    observations = record.get("OBSERVACIONES")
    if observations and len(observations) > 250:
        record["OBSERVACIONES"] = {
            "error": True,
            "code": "OBSERVATIONS_TOO_LONG"
        }


def validate_concept(record):
    concept = record.get("CONCEPTO")
    if concept and len(concept) > 2000:
        record["CONCEPTO"] = {
            "error": True,
            "code": "OBSERVATIONS_TOO_LONG"
        }


def validate_exchange_rate(record):
    pass


def validate_rfc(record):
    rfc = record.get("RFC")
    if rfc and isinstance(rfc, str):
        rfc_cleaned = rfc.replace("-", "")
        # Expresiones regulares para validar RFC de personas físicas y morales
        rfc_regex = re.compile(r'^(?:[A-ZÑ&]{3}|[A-ZÑ&]{4})\d{6}(?:[0-9A-Z]{3})$')

        if not rfc_regex.match(rfc_cleaned):
            record["RFC"] = {
                "error": True,
                "code": "INVALID_RFC_FORMAT"
            }
        else:
            record["RFC"] = rfc_cleaned  # RFC válido y limpio sin guiones
    else:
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
    if(data_key=='ID'):
        print("id")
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


def validate_field(field_name, record, session, errors, data, data_storage={}):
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
                    "01905186-4fed-7080-aeee-9c71a939f69a",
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
                    "01905186-4ff0-7041-93a3-404eff394ff9",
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
                    "01905186-4ff0-7041-93a3-404eff394ff9",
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
                    "01905186-4ff0-7041-93a3-404eff394ff9",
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
                "name": (operators.eq, clean_record_value(record.get("TIPOINGRESO"))),
                "object_status_id": (
                    operators.eq,
                    "01905186-4ff0-7041-93a3-404eff394ff9",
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
            "update_fields": {"short_name": "short_name"},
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
                    "01905186-4ff0-7041-93a3-404eff394ff9",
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
                    "01905186-4ff0-7041-93a3-404eff394ff9",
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
                    "01905186-4ff0-7041-93a3-404eff394ff9",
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
                    "01905186-4ff0-7041-93a3-404eff394ff9",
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
                    "01905186-4ff0-7041-93a3-404eff394ff9",
                ),
            },
            "joins": None,
            "additional_criteria": None,
            "required": True,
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
        },
        "IO_MONTH": {
            "model": CatMesesSat,
            "criteria": {"meses_sat": (operators.eq, clean_record_value(record.get("IO_MONTH")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "ELECTRONIC_POSTMARK": {
            "model": ElectronicPostmark,
            "criteria": {"meses_sat": (operators.eq, clean_record_value(record.get("UUID")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "INVOICES": {
            "model": Invoices,
            "criteria": {"meses_sat": (operators.eq, clean_record_value(record.get("UUID")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
        },
        "CUSTOMERS": {
            "model": Customers,
            "criteria": {"meses_sat": (operators.eq, clean_record_value(record.get("UUID")))},
            "joins": None,
            "additional_criteria": None,
            "required": True,
        }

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

        if field_name == "ID":
            data_storage["ID"] = result
            print(f"Información guardada en data_storage (ID): {data_storage}")

        if field_name == "CONTRATO":
            data_storage["CONTRATO"] = result
            print(f"Información guardada en data_storage (CONTRATO): {data_storage}")

        if field_name == "MONEDA":
            data_storage["MONEDA"] = result
            print(f"Información guardada en data_storage (MONEDA): {data_storage}")

        if field_name == "TASA_IVA":
            data_storage["TASA_IVA"] = result
            print(f"Información guardada en data_storage (TASA_IVA): {data_storage}")

        if data_storage.get("ID") and data_storage.get("CONTRATO") and data_storage.get(
                "TASA_IVA") and data_storage.get("MONEDA"):

            id_info = data_storage['ID'][0] if isinstance(data_storage['ID'], list) else data_storage['ID']
            contrato_info = data_storage['CONTRATO'][0] if isinstance(data_storage['CONTRATO'], list) else data_storage[
                'CONTRATO']

            iva_info = data_storage['TASA_IVA'][0] if isinstance(data_storage['TASA_IVA'], list) else data_storage[
                'TASA_IVA']
            moneda_info = data_storage['MONEDA'][0] if isinstance(data_storage['MONEDA'], list) else data_storage[
                'MONEDA']

            id_customer_id = id_info.get('customer_id')
            contrato_customer_id = contrato_info.get('customer_id')
            contrato_moneda_id = contrato_info.get('cat_moneda_sat_id')
            contrato_iva_id = contrato_info.get('cat_tax_id')

            id_iva_info = iva_info.get('cat_tax_id')
            id_moneda_info = moneda_info.get('cat_moneda_sat_id')

            if id_customer_id == contrato_customer_id:
                print("Validación exitosa: El customer_id en ID y CONTRATO coinciden.")
            else:
                print("Error: El customer_id en ID y CONTRATO no coinciden.")
                errors['CONTRATO'] = {
                    "error": True,
                    "code": "CONTRACT_ID_MISMATCH",
                }

            if contrato_iva_id == id_iva_info:
                print("Validación exitosa: El cat_tax_id en CONTRATO y TASA_IVA coinciden.")
            else:
                print("Error: El cat_tax_id en CONTRATO y TASA_IVA no coinciden.")
                errors['TASA_IVA'] = {
                    "error": True,
                    "code": "TAX_ID_MISMATCH",
                }
            if contrato_moneda_id == id_moneda_info:
                print("Validación exitosa: El cat_moneda_sat_id en CONTRATO y MONEDA coinciden.")
            else:
                print("Error: El cat_moneda_sat_id en CONTRATO y MONEDA no coinciden.")
                errors['MONEDA'] = {
                    "error": True,
                    "code": "MONEDA_ID_MISMATCH",
                }
            if errors:
                print(f"Errores detectados: {errors}")
            else:
                pass
                # data_storage.clear()


        else:
            print("Faltan datos para realizar la validación.")


def validation_for_cfdis_relationship(record, session, errors, data_storage={}):
    uuid_postmark = record.get("UUID")
    tiporelacion_sat = record.get("TIPORELACION")

    if not uuid_postmark and not tiporelacion_sat:
        return

    if uuid_postmark and not tiporelacion_sat:
        errors["TIPORELACION"] = {
            "error": True,
            "value": tiporelacion_sat,
            "code": "TIPORELACION_REQUIRED",
            "message": "TIPORELACION es requerido cuando UUID está presente."
        }
        return

    if tiporelacion_sat and not uuid_postmark:
        errors["UUID"] = {
            "error": True,
            "value": uuid_postmark,
            "code": "UUID_REQUIRED",
            "message": "UUID es requerido cuando TIPORELACION está presente."
        }
        return

    try:
        if uuid_postmark:
            uuid_result = validate(
                session,
                ElectronicPostmark,
                {"uuid_postmark": (operators.eq, uuid_postmark)},
                errors,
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
                errors["UUID"] = {
                    "error": True,
                    "value": uuid_postmark,
                    "code": "UUID_NOT_FOUND"
                }
                return

            invoice_id = uuid_result[0].get('cfdi_id')

            if invoice_id:
                customer_result = validate(
                    session,
                    Invoices,
                    {"invoice_id": (operators.eq, invoice_id)},
                    errors,
                    "UUID"
                )
                if not customer_result:
                    errors["UUID"] = {
                        "error": True,
                        "value": uuid_postmark,
                        "code": "INVOICE_NOT_FOUND"
                    }
                    return

                customer_id = customer_result[0].get('customer_id')
                if customer_id:
                    customer_result = validate(
                        session,
                        Customers,
                        {"customer_id": (operators.eq, customer_id)},
                        errors,
                        "UUID"
                    )
                    if not customer_result:
                        errors["UUID"] = {
                            "error": True,
                            "value": uuid_postmark,
                            "code": "CUSTOMER_NOT_FOUND"
                        }
                    else:
                        data_storage["CUSTOMER"] = customer_result
                        print(customer_result, 'customer_result')

    except Exception as e:
        errors["UUID"] = {
            "error": True,
            "value": uuid_postmark,
            "code": "VALIDATION_UUID_POSTMARK_ERROR",
            "message": str(e)
        }

    try:
        if tiporelacion_sat:
            tiporelacion_result = validate(
                session,
                CatTiporelacionSat,
                {"tiporelacion_sat": (operators.eq, tiporelacion_sat)},
                errors,
                "TIPORELACION"
            )

            if not tiporelacion_result:
                errors["TIPORELACION"] = {
                    "error": True,
                    "value": tiporelacion_sat,
                    "code": "TIPORELACION_NOT_FOUND"
                }

    except Exception as e:
        errors["TIPORELACION"] = {
            "error": True,
            "value": tiporelacion_sat,
            "code": "VALIDATION_ERROR",
            "message": str(e)
        }


def validate_customer(data_storage,errors,record):
    print(data_storage)
    if data_storage.get("ID") and data_storage.get("CUSTOMER"):
        id_info = data_storage['ID'][0] if isinstance(data_storage['ID'], list) else data_storage['ID']
        id_customer = data_storage['CUSTOMER'][0] if isinstance(data_storage['CUSTOMER'], list) else data_storage['CUSTOMER']
        if id_info.get('customer_id') !=id_customer.get('customer_id'):
            errors["CONTRATO"] = {
                "error": True,
                "value": record.get('CONTRATO'),
                "code": "VALIDATION_ERROR",
            }
        print(id_info)
        print(id_customer)


def batch_validation(session, data, errors):
    if isinstance(data, str):
        data = json.loads(data)

    for record in data:
        record_errors = {}
        updates = []

        data_storage = {}

        validate_public_general(record, session, record_errors)

        for field_name in list(record.keys()):
            if field_name in ["IO_PERIODICIDAD", "IO_MONTH"]:
                continue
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
                            data_storage,  # Pasar data_storage como parámetro
                        )
                    validate_quantity(detail)
                    validate_price(detail)
                    validate_discount(detail)
                    validate_concept(detail)
                    validate_product(detail, session, detail_errors)

                    if detail_errors:
                        updates.append((detail, detail_errors))
            else:
                validate_field(field_name, record, session, record_errors, record, data_storage)

        validate_invoice_cuenta_terceros(record, record_errors)

        validate_rfc(record)
        validate_observations(record)
        validate_exchange_rate(record)

        validate_main_record_fields(record, record_errors)

        validate_batch_invoice_details(record, record_errors, session)

        validate_contrato_based_on_cc(record, record_errors)
        validate_public_general(record, session, record_errors)

        validation_for_cfdis_relationship(record, session, record_errors, data_storage)

        validate_customer(data_storage,record_errors,record)
        if record_errors:
            updates.append((record, record_errors))

        for target_record, record_errors in updates:
            for key, value in record_errors.items():
                target_record[key] = value

        errors.append(record)

    return errors
