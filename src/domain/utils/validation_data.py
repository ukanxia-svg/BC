from result import Err
from domain.entities.batch.contracts import Contract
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
from domain.repositories.base_repository import BaseRepository
from domain.utils.constants import ErrorCode
from sqlalchemy import and_, or_, select
from sqlalchemy.sql import operators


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


def validate(session, model, criteria, errors, data_key: str):
    valid_criteria = {k: v for k, v in criteria.items() if v is not None}

    if not valid_criteria:
        errors.append(data_key)
        return

    repository = BaseRepository(model, session)
    result = repository.find_by(**valid_criteria)

    if not result:
        errors.append(data_key)


def batch_validation(session, data, errors):
    print(data, "data")

    validations = [
        ("id", Customers, {"short_name": data.get("id")}),
        ("rfc", CustomerNames, {"rfc": data.get("rfc")}),
        ("tasa_iva", CatTaxes, {"tax_number": data.get("tasa_iva")}),
        (
            "producto",
            CatProductosServiciosSat,
            {"cat_producto_servicio": data.get("producto")},
        ),
        ("medida", CatClaveunidadSat, {"claveunidad_sat": data.get("medida")}),
        (
            "moneda",
            CatMonedaSat,
            {
                "c_moneda": data.get("moneda"),
                "object_status_id": "fa81c17a-8a85-4329-9b07-3612251ccfbf",
            },
        ),
        ("forma", CatFormaPagoSat, {"formapago_sat": data.get("forma")}),
        ("ri", Company, {"ri": data.get("ri")}),
        ("contrato", Contract, {"short_name": data.get("contrato")}),  # No hay data =)
        ("tipo_ingreso", CatPaymentInvoice, {"short_name": data.get("tipo_ingreso")}),
        ("tipo_fact", CatInvoicingTypes, {"short_name": data.get("tipo_fact")}),
        ("subtipo_fact", CatInvoiceSubTypes, {"short_name": data.get("subtipo_fact")}),
        (
            "clase_operacion",
            CatInvoiceOperationClass,
            {"short_name": data.get("clase_operacion")},
        ),
        ("cp", CustomerAddress, {"zip_code": data.get("cp")}),
        ("uso", CatUsocfdiSat, {"usocfdi_sat": data.get("uso")}),
        ("mpago", CatMetodoPagoSat, {"metodopago_sat": data.get("mpago")}),
        ("serie", CatSeries, {"short_name": data.get("serie")}),
        ("tasa_iva_retenido", CatTaxes, {"tax_number": data.get("tasa_iva_retenido")}),
        ("uuid", ElectronicPostmark, {"uuid_postmark": data.get("uuid")}),
        (
            "tipo_relacion",
            CatTiporelacionSat,
            {"tiporelacion_sat": data.get("tipo_relacion")},
        ),
        ("tasa_ieps", CatTaxes, {"tax_number": data.get("tasa_ieps")}),
        (
            "regimen_ca",
            CatRegimenfiscalSat,
            {"regimenfiscal_sat": data.get("regimen_ca")},
        ),
    ]

    for data_key, model, criteria in validations:
        validate(session, model, criteria, errors, data_key)
