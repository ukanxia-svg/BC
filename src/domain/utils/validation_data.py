from sqlalchemy import func, or_, select, and_
from sqlalchemy.sql import operators
from sqlalchemy.sql.expression import cast
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy import String, Text
from sqlalchemy.inspection import inspect
from result import Err

from domain.entities.contracts.contracts import Contract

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


def validate(
    session,
    model,
    criteria,
    errors,
    data_key: str,
    joins=None,
    additional_criteria=None,
):
    filters = criteria_with_operators(model, criteria)
    if not filters:
        errors.append(data_key)
        return

    repository = BaseRepository(model, session)
    result = repository.find_by_with_joins(filters, joins, additional_criteria)

    if not result:
        errors.append(data_key)


def batch_validation(session, data, errors):
    for record in data["data"]:
        validations = [
            (
                "id",
                Customers,
                {
                    "short_name": (operators.eq, record.get("id")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            ("rfc", CustomerNames, {"rfc": (operators.eq, record.get("rfc"))}),
            (
                "match_id_rfc",
                Customers,
                {"short_name": (operators.eq, record.get("id"))},
                [(CustomerNames, CustomerNames.customer_id, Customers.customer_id)],
                {CustomerNames: {"rfc": (operators.eq, record.get("rfc"))}},
            ),
            (
                "tasa_iva",
                CatTaxes,
                {
                    "tax_number": (operators.eq, record.get("tasa_iva")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "producto",
                CatProductosServiciosSat,
                {"cat_producto_servicio": (operators.eq, record.get("producto"))},
            ),
            (
                "medida",
                CatClaveunidadSat,
                {
                    "claveunidad_sat": (operators.eq, record.get("medida")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "moneda",
                CatMonedaSat,
                {
                    "c_moneda": (operators.eq, record.get("moneda")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "forma",
                CatFormaPagoSat,
                {
                    "formapago_sat": (operators.eq, record.get("forma")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            ("ri", Company, {"ri": (operators.eq, record.get("ri"))}),
            (
                "contrato",
                Contract,
                {"short_name": (operators.eq, record.get("contrato"))},
            ),
            (
                "tipo_ingreso",
                CatPaymentInvoice,
                {
                    "short_name": (operators.eq, record.get("tipo_ingreso")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "tipo_fact",
                CatInvoicingTypes,
                {
                    "short_name": (operators.eq, record.get("tipo_fact")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "subtipo_fact",
                CatInvoiceSubTypes,
                {
                    "short_name": (operators.eq, record.get("subtipo_fact")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "clase_operacion",
                CatInvoiceOperationClass,
                {
                    "short_name": (operators.eq, record.get("clase_operacion")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            ("cp", CustomerAddress, {"zip_code": (operators.eq, record.get("cp"))}),
            (
                "uso",
                CatUsocfdiSat,
                {
                    "usocfdi_sat": (operators.eq, record.get("uso")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "mpago",
                CatMetodoPagoSat,
                {
                    "metodopago_sat": (operators.eq, record.get("mpago")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "serie",
                CatSeries,
                {
                    "short_name": (operators.eq, record.get("serie")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "tasa_iva_retenido",
                CatTaxes,
                {
                    "tax_number": (operators.eq, record.get("tasa_iva_retenido")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "uuid",
                ElectronicPostmark,
                {"uuid_postmark": (operators.eq, record.get("uuid"))},
            ),
            (
                "tipo_relacion",
                CatTiporelacionSat,
                {
                    "tiporelacion_sat": (operators.eq, record.get("tipo_relacion")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "tasa_ieps",
                CatTaxes,
                {
                    "tax_number": (operators.eq, record.get("tasa_ieps")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "regimen_ca",
                CatRegimenfiscalSat,
                {
                    "regimenfiscal_sat": (operators.eq, record.get("regimen_ca")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
            ),
            (
                "match_",
                CatInvoicingTypes,
                {
                    "short_name": (operators.eq, record.get("tipo_fact")),
                    "object_status_id": (
                        operators.eq,
                        "fa81c17a-8a85-4329-9b07-3612251ccfbf",
                    ),
                },
                [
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
            ),
        ]

        for validation in validations:
            if len(validation) == 5:
                data_key, model, criteria, joins, additional_criteria = validation
            elif len(validation) == 4:
                data_key, model, criteria, joins = validation
                additional_criteria = None
            else:
                data_key, model, criteria = validation
                joins = None
                additional_criteria = None
            validate(
                session, model, criteria, errors, data_key, joins, additional_criteria
            )
