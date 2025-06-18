from decimal import Decimal
from result import Err
import uuid
from uuid_extensions import uuid7
from infrastructure.session_manager import SessionManager
from domain.repositories.catalogs.catalogs_repository import CatalogsRepository
from domain.utils.replace_to_str import replace_to_str
from decimal import ROUND_DOWN
from domain.utils.constants import Subsidiaries, TZ
from domain.utils.status_enums import Taxes
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.repositories.catalogs.cat_invoice_subcategories_repository import CatInvoiceSubTypesRepository
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.repositories.catalogs.cat_invoice_operation_class_repository import CatInvoiceOperationClassRepository
from domain.repositories.catalogs.cat_usocfdi_filter_tax_regime import Cat_usocfdi_filter_tax_regime_repository
from domain.repositories.customer.customers import CustomerRepository
from domain.entities.filter import FilterInvoicesBatch, FilterInvoiceBuilder
from domain.repositories.companies.company import CompanyRepository
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.repositories.base_repository import BaseRepository
from domain.repositories.electronic_postmark.electronic_postmark import (
    ElectronicPostmarkRepository,
)

import logging
logger = logging.getLogger(__name__)

def build_invoice_json(data):
    result = []
    try:
        with SessionManager() as session_manager:
            catalog_repo = CatalogsRepository(session_manager=session_manager)
            postmark_repository = ElectronicPostmarkRepository(session_manager=session_manager)
            customer_repo = CustomerRepository(session_manager=session_manager)
            company_repo = CompanyRepository(model=None, session=session_manager.session)
            cat_tax_repository = CatTaxesRepository(model=None, session=session_manager)
            usocfdi_repo = Cat_usocfdi_filter_tax_regime_repository(session_manager=session_manager)
            invoice_subcat_repo = CatInvoiceSubTypesRepository(model=None, session=session_manager)
            invoice_opclass_repo = CatInvoiceOperationClassRepository(model=None, session=session_manager)
            repository = BaseRepository(model=None, session=session_manager.session)

            for req in data.get("invoice_request", []) or data.get("data",[]):    
                invoice_list = req.get("invoice")
                if not invoice_list or not isinstance(invoice_list, list) or len(invoice_list) == 0:
                    raise ValueError(f"Faltan datos de factura")
    
                inv = invoice_list[0]
                invoice = build_invoice_summary(
                    req,
                    inv,
                    repository, 
                    catalog_repo,
                    usocfdi_repo,
                    invoice_opclass_repo,
                    cat_tax_repository
                )
                result.append({
                    "invoice": invoice,
                })
            return {"data": result}
    except Exception as e:
        logger.error(e, exc_info=True, stack_info=True)
        raise Err(e)
    
def build_invoice_summary(req, inv, repository, catalog_repo, usocfdi_repo, invoice_opclass_repo, cat_tax_repository):
    result = []
    errors = []
    invoice_id = inv.get("invoice_id")

    try: 
        detail_data_list = inv.get("invoicedetail", [])
        customer_data = inv.get("customer",[{}])[0]
        general_public = inv.get("general_public", {})
        related_cfdis = inv.get("related_cfdis", [])
        contracts = inv.get("contracts", [])

        currency = inv.get("currency", "MXN") if inv.get("currency", "MXN") else inv.get("moneda_value", "MXN") or "MXN" 
        forma_pago = inv.get("formapago", "") if inv.get("formapago", "") else inv.get("forma_pago_value", "")
        metodo_pago = inv.get("metodopago", "") if inv.get("metodopago", "") else inv.get("metodo_pago_value", "")
        uso_cfdi = inv.get("usocfdi", "") if inv.get("usocfdi", "") else customer_data.get("usocfdi_sat", "")
        subsidiary_id = inv.get("subsidiary_id", Subsidiaries.NACIONAL.value)
        iva_number = inv.get("iva_tax_number", "0.0")

        #print(f"iva_data: {iva_data}")
        filter_tax = FilterInvoiceBuilder(subsidiary_id=subsidiary_id, cat_type_tax_id=Taxes.IVA.value, tax_number=iva_number)
        iva_result = cat_tax_repository.get_tax_by_subsidiary(filter_tax)
        iva_data = transform_result(iva_result)

        moneda = repository.find_by_short_name(CatMonedaSat, currency)
        formapago = catalog_repo.get_formapago_data_by_formapago_sat(forma_pago)
        metodopago = repository.find_by_short_name(CatMetodoPagoSat, metodo_pago)
        usocfdi = usocfdi_repo.get_usocfdi_data_by_usocfdi(uso_cfdi)
        
        invoice_details = build_invoice_details(detail_data_list, catalog_repo)
        if not invoice_details:
            errors[f"Error en el armado del detalle: {invoice_details}"]
            raise ValueError(f"Error: {errors}")
        
        invoice_fixed_data = build_invoice_fixed_data(customer_data,invoice_id, usocfdi)
        if not invoice_fixed_data:
            errors[f"Error en el armado del fix_data: {invoice_fixed_data}"]
            raise ValueError(f"Error: {errors}")
        
        invoice_classification = build_invoice_classification(inv, repository, invoice_opclass_repo, req)
        if not invoice_classification:
            errors[f"Error en el armado de Clasificacion: {invoice_classification}"]
            raise ValueError(errors)

        invoice_data = {
            "observations": inv.get("observations", ""),
            "cost_center": inv.get("cost_center", ""),
            "ri": inv.get("ri", ""),
            "exchange_rate": inv.get("exchange_rate", ""),
            "requesting_user": inv.get("requesting_user", ""),
            "subsidiary_id": subsidiary_id,
            "invoice_details": invoice_details, #---------------Invoice Detals-------------------------
            "invoice_fixed_data": invoice_fixed_data, #---------------Invoice Fixed Data-------------------------
            "invoice_classification": invoice_classification, #---------------Invoice Classification-------------------------
            "invoice_id": invoice_id,
            "show_address_pdf": inv.get("show_address_pdf", False) if inv.get("show_address_pdf", False) else False,
            "manual_send": inv.get("manual_send", False) if inv.get("manual_send", False) else False,
            "serie_value": inv.get("serie_value", "") if inv.get("serie_value", "") else "",
            "iva_cat_taxes_id": str(iva_data["cat_tax_id"]) if iva_data else None,
            "IVA": str(iva_data["tax_percentage"]) if iva_data else "0",
            "tax_value": str(iva_data["tax_number"] )if iva_data else "0.0",
            "tax_number": iva_number,
            "cat_metodopago_sat_id": str(getattr(metodopago, "cat_metodopago_sat_id", None)) if metodopago else None,
            "metodo_pago_value": metodo_pago if metodo_pago else "",
            "cat_moneda_sat_id": str(getattr(moneda, "cat_moneda_sat_id", None)) if moneda else None,
            "moneda_value": str(getattr(moneda, "c_moneda", "")) if moneda else "",
            "company_id": inv.get("company_id", None) if inv.get("company_id", None) else customer_data.get("company_id", None),
            "cat_serie_id": inv.get("cat_serie_id", None) if inv.get("cat_serie_id", None) else None,
            "business_area_id": inv.get("business_area_id", None) if inv.get("business_area_id", None) else None,
            "zip_code_company": inv.get("zip_code_company", "") if inv.get("zip_code_company", "") else customer_data.get("zip_code", ""),
            "regimen_fiscal_emisor_value": inv.get("regimen_fiscal_emisor_value", "") if inv.get("regimen_fiscal_emisor_value", "") else customer_data.get("regimenfiscal_sat", ""),
            "sender_address_id": inv.get("sender_address_id", None) if inv.get("sender_address_id", None) else None,
            "cat_formapago_sat_id": str(getattr(formapago, "cat_formapago_sat_id", None)) if formapago else None,
            "forma_pago_value": str(getattr(formapago, "formapago_sat", None)) if formapago else None,
            "subTotal": inv.get("subtotal") if inv.get("subtotal") else "0",
            "total": inv.get("total") if inv.get("total") else "0",
            "discount": inv.get("discount","") if inv.get("discount","") else "0",
        }

        if related_cfdis:
            invoice_related_cfdis = build_invoice_related_cfdis(related_cfdis)
            if invoice_related_cfdis:
                invoice_data["related_cfdis"] = invoice_related_cfdis
            else:
                errors[f"Error en el armado de Related_cfdis: {invoice_related_cfdis}"]
                raise ValueError(errors)
        if general_public:
            invoice_geneal_public = build_invoce_general_public(general_public)
            if invoice_geneal_public:
                invoice_data["general_public"] = invoice_geneal_public
            else:
                errors[f"Error en el armado de Genaral_public: {invoice_geneal_public}"]
                raise ValueError(errors)
        if contracts:
            invoice_contract = build_invoice_contracts(contracts)
            if invoice_contract:
                invoice_data["contracts"] = invoice_contract
            else:
                errors[f"Error en el armado de Contracts: {invoice_contract}"]
                raise ValueError(errors)
        result.append(invoice_data)
    except Exception as row_exception:
        errors.append({
            "message": f"Excepción inesperada: {str(row_exception)}"
        })
        return errors
    if not result:  
        raise ValueError(f"Faltan datos en 'invoice_summary': {errors}")
    return result


def build_invoice_fixed_data(customer, invoice_id, usocfdi):
    result = []  
    result.append({
        "invoice_fixed_data_id": str(uuid7()),
        "invoice_id": invoice_id,
        "cat_usocfdi_sat_id": getattr(usocfdi, "cat_usocfdi_sat_id", None),
        "customer_id": customer.get("customer_id"),
        "customer_name_id": customer.get("customer_name_id"),
        "customer_address_id": customer.get("customer_address_id"),
        "cat_regimenfiscal_sat_id": customer.get("cat_regimenfiscal_sat_id", None),
        "regimen_fiscal_value": customer.get("regimen_fiscal", "") if customer.get("regimen_fiscal") else customer.get("regimenfiscal_sat", ""),
        "name": customer.get("name", ""),
        "rfc": customer.get("rfc", ""),
        "short_name": customer.get("short_name", ""),
        "locality": customer.get("locality", ""),
        "cie_sap": customer.get("cie_sap", ""),
        "borough": customer.get("borough", ""),
        "state": customer.get("state", ""),
        "street": customer.get("street", ""),
        "neighborhood": customer.get("neighborhood", ""),
        "usocfdi_sat": getattr(usocfdi, "usocfdi_sat", ""),
        "cp": customer.get("cp", ""),
        "outdoor_number": customer.get("outdoor_number", ""),
        "indoor_number": customer.get("indoor_number", ""),
        "country": customer.get("country", ""),
        "country_sat_key": customer.get("country_sat_key", ""),
        "domicilio": customer.get("domicilio", ""),
    })

    if not result:
        return("Faltan datos en 'invoice_fixed_data'.")
    return result[0]

def build_invoice_classification(inv, repository, invoice_opclass_repo, req):
    
    result = []   
    classification = inv.get("clasification", [{}])[0]

    if not classification:
        payment_invoice = repository.find_by_short_name(CatPaymentInvoice, inv["payment_invoice"])
        invoice_type = repository.find_by_short_name(CatInvoicingTypes, inv["invoice_type"]) 
        invoice_subcategory = repository.find_by_short_name(CatInvoiceSubTypes, inv["invoice_subcat"])

        filter_operation = FilterInvoicesBatch(
            subcategory_id=invoice_subcategory.cat_invoice_subcategory_id,
            short_name=inv["operation_class"],
        )
        operation_result = invoice_opclass_repo.get_invoice_opration_class_by_filters(
            filter_operation
        )
        operation_data = transform_result(operation_result)

        result.append({
            "invoice_classification_id": str(uuid7()),
            "cat_invoice_type_id": invoice_type.cat_invoice_type_id,
            "cat_invoice_subcategory_id": invoice_subcategory.cat_invoice_subcategory_id,
            "cat_invoice_operation_class_id": operation_data["cat_invoice_operation_class_id"] ,
            "cat_payment_invoice_id": payment_invoice.cat_payment_invoice_id,
        })
    else:
        result.append({
            "invoice_classification_id": classification.get("invoice_classification_id"),
            "cat_invoice_type_id": classification.get("cat_invoice_type_id"),
            "cat_invoice_subcategory_id": classification.get("cat_invoice_subcategory_id"),
            "cat_invoice_operation_class_id": classification.get("cat_invoice_operation_class_id"),
            "cat_payment_invoice_id": classification.get("cat_payment_invoice_id"),
        })
    if not result:
        return("Faltan datos en 'invoice_classification'.")
    return result[0]

def build_invoice_details(detail_data_list, catalog_repo):
    result = []
    for detail_data in detail_data_list:
        producto = catalog_repo.get_productoServicio_data_by_productoServicio(detail_data["producto"])
        unidad = catalog_repo.get_clave_unidad_data_by_clave_unidad(detail_data["medida"])

        cuenta_terceros = detail_data.get("invoice_cuenta_terceros", {})

        cuenta_data = {
            "cat_claveunidad_sat_id": unidad.cat_claveunidad_sat_id if unidad else None,
            "unidad_medida_m_u": unidad.description if unidad else "",
            "cat_producto_servicio_id": producto.cat_producto_servicio_id if producto else detail_data.get("cat_producto_servicio_id", None),
            "invoice_detail_id": uuid7(),
            "decimals": detail_data.get("decimals", "4"),
            "quantity": detail_data.get("quantity", ""),
            "clave_unidad_value": unidad.claveunidad_sat if unidad else "",
            "discount": detail_data.get("discount", ""),
            "producto_servicio_value": producto.cat_producto_servicio if producto else detail_data.get("producto_servicio_value",""),
            "unit_price": detail_data.get("unit_price", ""),
            "description": detail_data.get("description", "") if detail_data.get("description") else "",
            "cuenta_predial_numero": detail_data.get("cuenta_predial_numero", ""),
            "objeto_impuesto": detail_data.get("objeto_impuesto", "02"),
            "description": detail_data.get("concept", "")
        }
        if cuenta_terceros:
            invoice_cuanta_terceros = build_invoice_cuenta_terceros(cuenta_terceros)
            if invoice_cuanta_terceros:
                cuenta_data["invoice_cuenta_terceros"] = invoice_cuanta_terceros

        result.append(cuenta_data)
    if not result:
        return(f"Faltan datos en 'invoice_details'")
    return result

def build_invoice_related_cfdis(related_cfdis_data):
    result = []
    if isinstance(related_cfdis_data, list):
        for relation in related_cfdis_data:
            result.append({
                "cfdi_relationship_id": relation.get("cfdi_relationship_id"),
                "document_id": relation.get("document_id", None),
                "related_document_id": relation.get("related_document_id", None),
                "cat_document_type_id": to_uuid(relation.get("cat_document_type_id", None)),
                "date": relation.get("date", None),
                "cat_tiporelacion_sat_id": relation.get("cat_tiporelacion_sat_id", None),
                "object_status_id": relation.get("object_status_id", None),
                "is_cancellation": relation.get("is_cancellation", ""),
            })
    else:
        result.append(related_cfdis_data)
    if not result:
        return("Faltan datos en 'Related_cfdis'.")
    return result

def build_invoice_cuenta_terceros(cuenta_terceros_data):
    result = []
    if isinstance(cuenta_terceros_data, list):
        for cuenta_data in cuenta_terceros_data:
            result.append({
                "invoice_cuenta_terceros_id":cuenta_data.get("invoice_cuenta_terceros_id"),
                "rfc": cuenta_data.get("rfc", ""),
                "name": cuenta_data.get("name", ""),
                "cp": cuenta_data.get("cp", ""),
                "cat_regimenfiscal_sat_id": cuenta_data.get("cat_regimenfiscal_sat_id")
            })
    else:
        result.append(cuenta_terceros_data)
    if not result:
        return("Faltan datos en 'Cuenta_terceros'.")
    return result[0]

def build_invoce_general_public(general_public_data,):
    result = []
    general_public = {
        "perioricidad_value": general_public_data.get("perioricidad_value"),
        "meses_value": general_public_data.get("meses_value"),
        "general_public_id": general_public_data.get("general_public_id"),
        "document_id": general_public_data.get("document_id"),
        "cat_meses_sat_id": general_public_data.get("cat_meses_sat_id"),
        "cat_periodicidad_sat_id": general_public_data.get("cat_periodicidad_sat_id"),
        "year": general_public_data.get("year", ""),
        "cat_document_type_id": general_public_data.get("cat_document_type_id"),
    }
    result.append(general_public)
    if not result:
        return("Faltan datos en 'General_public'.")
    return result[0]

def build_invoice_contracts(contracts_data):
    result = []
    if isinstance(contracts_data, list):
        for contact in contracts_data:
            result.append({
                "contract_invoice_id": contact.get("contract_invoice_id"),
                "invoice_id": contact.get("invoice_id", None),
                "contract_id": contact.get("contract_id", None),
                "amount_to_bill": contact.get("amount_to_bill", ""),
                "percentage": contact.get("percentage", "0.0"),
                "total_amount": contact.get("total_amount", "0.0"),
                "object_status_id": contact.get("object_status_id", None)
            })
    else:
        result.append(contracts_data)
    if not result:
        return("Faltan datos en 'Contracts'.")
    return result

def to_uuid(value):
        if value and not isinstance(value, uuid.UUID):
            try:
                return uuid.UUID(str(value))
            except ValueError:
                pass
        return value  

def transform_result(results):
    result_list = [
        replace_to_str({column: getattr(result, column) for column in result._fields})
        for result in results
    ]

    return next(iter(result_list), None)