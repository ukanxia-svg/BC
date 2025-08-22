import json
import pendulum
import copy
import re
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.utils.constants import Subsidiaries, TZ, ErrorCode, OkCode, CatDocumentTypes, CatRegimenfiscalSat, CatTipoRelacionSat, Features
from domain.entities.invoice.invoices_batch import InvoicesBatch, InvoicesBatchDetail
from domain.utils.status_enums import Generico, Taxes, rfc_public, PagosCopan, Usocfdi
from uuid_extensions import uuid7
from infrastructure.session_manager import SessionManager
from sqlalchemy import update
from domain.utils.replace_to_str import replace_to_str, replace_none
from domain.repositories.base_repository import BaseRepository
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.repositories.catalogs.cat_invoice_subcategories_repository import (
    CatInvoiceSubTypesRepository,
)
from domain.repositories.catalogs.cat_invoice_operation_class_repository import (
    CatInvoiceOperationClassRepository,
)
from domain.repositories.companies.company import CompanyRepository
from domain.repositories.catalogs.cat_usocfdi_filter_tax_regime import (
    Cat_usocfdi_filter_tax_regime_repository,
)
from domain.repositories.catalogs.catalogs_repository import CatalogsRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.filter import FilterInvoicesBatch, FilterContract
from domain.repositories.electronic_postmark.electronic_postmark import (
    ElectronicPostmarkRepository,
)
from application.actions.invoice.invoice import process_invoice_data
from application.actions.invoice.invoice_batch_build import invoices_batch_create_build
from domain.repositories.Contract.contract import ContractRepository
from application.actions.invoice.invoice import validate_balance_contract
from decimal import Decimal, ROUND_DOWN, InvalidOperation
import numbers
from domain.utils.flags import handle_flag

import logging

logger = logging.getLogger(__name__)

@register_action("billing-collect.invoices-batch.create.in")
def invoices_batch_front(data, context):
    flag = handle_flag(Features.FEATURE_FLAG_BATCH_KEY.value)
    if not flag:
        process = invoices_batch_create(data, context)
        if isinstance(process, Err):
            return Err(f"Error: {process}")
        return process
    else:
        process = invoices_batch_create_build(data, context)
        if isinstance(process, Err):
            return Err(f"Error: {process}")
        return process

def invoices_batch_create(data, context):
    try:
        normalized_data = _prepare_normalized_data(data)
        if not normalized_data:
            return _handle_final_response([], normalized_data, context)
        
        errors = _process_batch_data(normalized_data, context)
        return _handle_final_response(errors, normalized_data, context)
        
    except Exception as e:
        return _handle_database_error(e)


def _prepare_normalized_data(data):
    data_dict = json.loads(json.dumps(data))
    return normalize_keys(data_dict)


def _process_batch_data(normalized_data, context):
    try:
        with SessionManager() as session_manager:
            errors = []
            batch_config = _get_batch_configuration(context)
            
            for row in normalized_data.get("data", []):
                if not row:
                    continue
                    
                row_errors = _process_single_row(row, batch_config, session_manager)
                errors.extend(row_errors)
                
            session_manager.session.commit()
            return errors
            
    except Exception as e:
        raise e


def _get_batch_configuration(context):
    return {
        'object_status_id': Generico.ACTIVO.value,
        'subsidiary_id': Subsidiaries.NACIONAL.value,
        'created_at': pendulum.now(tz=TZ),
        'created_by': context["email"],
        'date_batch': pendulum.now(TZ).start_of("day")
    }


def _process_single_row(row, batch_config, session_manager):
    errors = []
    
    try:
        _configure_row_data(row, batch_config)
        invoices_batch_data = InvoicesBatch(**row)
        session_manager.session.add(invoices_batch_data)
        
    except Exception as e:
        errors.append(f"Error al procesar batch: {str(e)}")
        return errors
    
    detail_errors = _process_row_details(row, batch_config, session_manager)
    errors.extend(detail_errors)
    
    return errors


def _configure_row_data(row, batch_config):
    row["object_status_id"] = batch_config['object_status_id']
    row["process_type"] = 1 if row.get("cost_center") else 0
    row["date_batch"] = batch_config['date_batch']
    row["created_at"] = batch_config['created_at']
    row["created_by"] = batch_config['created_by']
    row["updated_at"] = batch_config['created_at']
    row["updated_by"] = batch_config['created_by']
    row["subsidiary_id"] = batch_config['subsidiary_id']


def _process_row_details(row, batch_config, session_manager):
    errors = []
    
    for detail in row.get("batchinvoicedetaildata", []):
        if not detail:
            continue
            
        try:
            _configure_detail_data(detail, row, batch_config)
            invoices_batch_detail = InvoicesBatchDetail(**detail)
            session_manager.session.add(invoices_batch_detail)
            
        except Exception as e:
            errors.append(f"Error al procesar batch: {str(e)}")
            
    return errors


def _configure_detail_data(detail, row, batch_config):
    detail["invoice_batch_id"] = row.get("invoice_batch_id")
    detail["created_at"] = batch_config['created_at']
    detail["created_by"] = batch_config['created_by']
    detail["updated_at"] = batch_config['created_at']
    detail["updated_by"] = batch_config['created_by']


def _handle_database_error(e):
    error_message = str(e)
    match = re.search(r'\(psycopg2\.errors\.[A-Za-z]+\) (.+)', error_message)
    
    if match:
        error_message = match.group(1)
    else:
        error_message = "Algunos datos no son correctos"
    
    logger.error(error_message, exc_info=True, stack_info=True)
    return Err(f"Error: {error_message}")


def _handle_final_response(errors, normalized_data, context):
    if errors:
        return Err(errors, details=errors)
    
    response = invoice_batch_get_ids(normalized_data, context)
    
    if isinstance(response, Ok):
        return Ok(response.value)
    elif isinstance(response, Err):
        return Err(f"Error occurred: {response.value}")
    else:
        return Err("Finish: Unexpected response type")


def normalize_keys(data):

    special_keys = {
        "AREA": "business_area_short_name",
        "ID": "customers_short_name",
        "OBSERVACIONES": "observations",
        "CC": "cost_center",
        "MONEDA": "moneda_short_name",
        "CUENTAMAYOR": "cuenta_mayor",
        "CUENTAPREDIAL": "cuenta_predial_numero",
        "CONTRATO": "contract_short_name",
        "TASA_IVA": "iva_tax_number",
        "FORMA": "formapago_sat",
        "RI": "ri",
        "TASAIVARETENIDO": "withheld_iva_tax_number",
        "TASA_IEPS": "ieps_tax_number",
        "TASA_RETENCION": "amount_retained",
        "TIPOCAMBIO": "exchange_rate",
        "TIPOINGRESO": "payment_invoice_name",
        "TIPOFACT": "invoice_type_short_name",
        "TIPORELACION": "tiporelacion_sat",
        "SUBTIPOFACT": "invoice_subcat_short_name",
        "CLASEOPERACION": "invoice_oper_class_short_name",
        "SOLICITAFACT": "requesting_user",
        "USO": "usocfdi_sat",
        "MPAGO": "metodopago_short_name",
        "NUMREGIDTRIB": "identificacion_trib",
        "RAZON_CA": "ct_name",
        "REFCLIENTE": "related_customer",
        "REGIMEN_CA": "ct_regimenfiscal_sat",
        "SERIE": "serie_short_name",
        "SERIALNUMBER": "serial_number",
        "PRECIOUNITARIO": "unit_price",
        "UUID": "related_invoice",
        "IO_YEAR": "gp_year",
        "IO_PERIODICIDAD": "gp_periodicidad_sat",
        "IO_MONTH": "gp_meses_sat",
        "RFC_CA": "ct_rfc",
        "CP_CA": "ct_cp",
        "CANTIDAD": "quantity",
        "PRECIOUNITARIO": "unit_price",
        "DESCUENTO": "discount",
        "PRODUCTO": "cat_producto_servicio",
        "MEDIDA": "claveunidad_sat",
        "CONCEPTO": "description",
        "TASA_IMP_LOCAL": "local_tax_fee",
        "FACTOR_IMP_LOCAL": "local_tax_factor",
        "TIPO_IMP_LOCAL": "local_tax_type",
        "FILENAME": "file_name",
    }

    def to_snake_case(key):
        return re.sub(r"(?<!^)(?=[A-Z])", "", key).lower()

    def normalize(item):
        if isinstance(item, dict):
            return {
                special_keys.get(k, to_snake_case(k)): normalize(v)
                for k, v in item.items()
            }
        elif isinstance(item, list):
            return [normalize(i) for i in item]
        else:
            return item

    return normalize(data)

def generate_payload(data, context):
    json_invoices = {}
    json_invoices.setdefault("invoice", [])
    solicitudes_aceptadas = {}
    error = "" 
    typeProcess = 1
    json_result = None
    try:
        with SessionManager() as session_manager:
            for row in data.get("data", []):
                if row and (row.get("cost_center") or row.get("contract_short_name")):
                    new_row = copy.deepcopy(row)
                    new_row = defaultInvoiceJson(new_row)
                    row, new_row = dataInvoices(context, row, new_row)
                    row, new_row, msjError = customerCompany(context, row, new_row)
                    error = (f"{error}{msjError}")

                    row, new_row, error = batch_details(context, row, new_row, error)
                    row, new_row, error, typeProcess = other_validations(context, row, new_row, error)
                    fields_to_remove = [
                        "rfc",
                        "formapago_sat",
                        "business_area_short_name",
                        "payment_invoice_name",
                        "invoice_type_short_name",
                        "usocfdi_sat",
                        "invoice_subcat_short_name",
                        "invoice_oper_class_short_name",
                        "metodopago_short_name",
                        "customers_short_name",
                        "invoice_batch_id",
                        "object_status_id",
                        "created_at",
                        "date_batch",
                        "created_by",
                        "cp",
                        "objeto_impuesto",
                        "moneda_short_name",
                        "iva_tax_number",
                        "serie_short_name",
                        "file_name",
                        "process_type",
                        "gp_year",
                        "gp_periodicidad_sat",
                        "gp_meses_sat", "contract_short_name",
                        "related_invoice","tiporelacion_sat",
                        "amount_retained", "updated_at", "updated_by",
                        "format_stamp"
                    ]
                    for field in fields_to_remove:
                        new_row.pop(field, None)
                    logger.info(f" request_id: {context.get('request_id')} - response:new_row: {json.dumps(new_row, indent=4, default=str)}")

                    json_invoices = is_payload_valid(row, new_row, solicitudes_aceptadas, json_invoices)
                    invoices_batch_data = InvoicesBatch(**row)
                    session_manager.session.merge(invoices_batch_data)
                
                else:
                    error = "Falta centro de costo o contrato, "
                    
            json_result = json_invoices
            session_manager.session.commit()
    except Exception as e:
        logger.error(e, exc_info=True, stack_info=True)
    
    return json_result, typeProcess, solicitudes_aceptadas, error

def is_payload_valid(row, new_row, solicitudes_aceptadas, json_invoices):
    if row["process_type"] == 2:
        solicitudes_aceptadas[row["invoice_batch_id"]] = new_row[
            "invoice_id"
        ]
        json_invoices["invoice"].append(new_row)

    return json_invoices

def invoice_batch_get_ids(data, context):
    totalPeticiones = len(data.get("data", []))
    try:      
        json_result, typeProcess, solicitudes_aceptadas, error = generate_payload(data, context)
        response = process_invoice_data(json_result, context)
    except Exception as e:
        logger.error(e, exc_info=True, stack_info=True)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)

    logger.info(f"request_id: {context.get('request_id')} - Respuesta: {response}")

    if typeProcess != 2:
        error = error[:-2]
        return Ok(f" {error}")

    folios = []
    if response:
        folios = [
            msg.split(": ")[1]
            for msg in response
            if ": " in msg and msg.split(": ")[0] == OkCode.INVOICE_SUCCESS.value
        ]  

        if not folios:
            return Ok("No se creo factura")

        filtered_solicitudes = [
            (key, value, folios[0])
            for key, value in solicitudes_aceptadas.items()
        ]

        feedback = {"success": len(folios), "fail": (totalPeticiones - len(folios))}
        if response:
            update_invoices_batch(context, filtered_solicitudes)
        else:
            return Ok("No one invoices created")
    elif isinstance(response, Err):
        return Err(f"Error: Problema al crear factura: {response}")
    else:
        logger.info(f"request_id: {context.get('request_id')} - Error en la respuesta: {response}")
        feedback = "Problema al crear factura"

    return Ok((folios, feedback))

def update_invoices_batch(context, solicitudes):
    with SessionManager() as session_manager:
        for batch_id, invoice_id, folio in solicitudes:
            if not all([batch_id, invoice_id, folio]):
                logger.warning(f"Datos de batch inválidos para actualizar: {batch_id}, {invoice_id}, {folio}")
                continue
            logger.info(f"\n request_id: {context.get('request_id')} - batch_id: {batch_id} con  invoice_id: {invoice_id} y folio: {folio} ")
            stmt = (
                update(InvoicesBatch)
                .where(InvoicesBatch.invoice_batch_id == batch_id)
                .values(invoice_id=invoice_id, tracking_folio=folio)
            )
            session_manager.session.exec(stmt)
        session_manager.session.commit()

def defaultInvoiceJson(new_row):
    new_row = dict(new_row)
    new_row.pop("batchinvoicedetaildata", None)
    new_row.setdefault("invoice_details", [])
    new_row.setdefault("invoice_fixed_data", {})
    new_row.setdefault("invoice_classification", {})
    new_row.setdefault("related_cfdis", [])
    new_row.setdefault("general_public", {})
    new_row.setdefault("contracts", [])
    new_row["invoice_id"] = str(uuid7())
    new_row["invoice_fixed_data"]["invoice_fixed_data_id"] = str(uuid7())
    new_row["invoice_fixed_data"]["invoice_id"] = new_row.get("invoice_id")
    new_row["invoice_classification"]["invoice_classification_id"] = str(uuid7())
    new_row["show_address_pdf"] = False
    new_row["manual_send"] = False
    new_row["objeto_impuesto"] = ""

    return new_row

def retainedLocalDetail(detail, new_detail):
    error = ""

    tax_factor = detail.get("local_tax_factor", "")
    if tax_factor is not None and tax_factor.strip().upper() not in {"TASA", "CUOTA"}:
        error = f"{error}FACTOR_IMP_LOCAL no valido, "
    tax_type = detail.get("local_tax_type", "RETENCION")
    if tax_type is not None and tax_type.strip().upper() != "RETENCION":
        tax_type = "RETENCION"
    try:
        tax_fee = Decimal(detail.get("local_tax_fee", "0").strip())
    except (InvalidOperation, ValueError):
        tax_fee = Decimal("1")
        error = f"{error}TASA_IMP_LOCAL no valido, "
    if (tax_fee % 1 != 0) or (
            tax_factor.strip().upper() == "TASA" and not (1 <= tax_fee <= 100)
        ):
        error = f"{error}TASA_IMP_LOCAL no valido, "
    new_detail["local_tax_factor"] = detail.get("local_tax_factor", "")
    new_detail["local_tax_type"] = tax_type
    new_detail["local_tax_fee"] = detail.get("local_tax_fee", "")
    
    return new_detail, error

def validateDetail(detail):
    columns = {
        "description": "Falta concepto",
        "cat_claveunidad_sat_id": "Calve de unidad incorrecta",
        "cat_producto_servicio_id": "producto_servicio incorrecto",
    }

    detail = popEmpty(detail)

    return detail, searchColumsInJson(detail, columns)

def popEmpty(row):
    for k in row.keys():
        if not (is_valid_variable(row[k])):
            row[k] = ''

    return row

def validateFixed(fixed):

    columns = {
        "customer_id": "No hay cliente",
        "customer_name_id": "Cliente no tiene razon social",
        "customer_address_id": "Cliente no tiene direccion",
        "cat_usocfdi_sat_id": "Uso CFDI incorrecto",
        "cat_regimenfiscal_sat_id": "No hay Régimen fiscal",
        "short_name": "Clave cliente incorrecto",
        "rfc": "RFC incorrecto",
        "name": "No hay nombre de cliente",
        "cp": "CP incorrecto",
        "country": "País incorrecto",
        "country_sat_key": "Clave de país incorrecto",
    }
    fixed = popEmpty(fixed)

    return fixed, searchColumsInJson(fixed, columns)


def validateClassification(row):
    columns = {
        "invoice_classification_id": "Clasificación de factura invalido",
        "cat_invoice_type_id": "Tipo de factura invalido",
        "cat_invoice_subcategory_id": "Subcategoria de factura invalido",
        "cat_payment_invoice_id": "Pago de factura invalido",
    }

    row = popEmpty(row)

    return row, searchColumsInJson(row, columns)

def validateGp(row):
    columns = {
        "cat_periodicidad_sat_id": "Periodicidad SAT incorrecto",
        "cat_meses_sat_id": "Meses SAT incorrecto", 
        "year": "Año incorrecto",
    }

    row = popEmpty(row)

    return row, searchColumsInJson(row, columns)

def validateCompany(row):
    columns = {
        "company_id": "No hay compañía",
        "cat_serie_id": "Serie incorrecto",
        "business_area_id": "Area incorrecta",
        "regimen_fiscal_emisor_value": "Régimen fiscal de compañía invalido",
    }

    return searchColumsInJson(row, columns)

def setTypeProcess(row):

    columns = {
        "tax_value": "Tasa iva incorrecto",
        "metodo_pago_value": "metodo de pago incorrecto",
        "forma_pago_value": "Forma de pago incorrecto",
        "moneda_value": "Moneda incorrecta",
        "subsidiary_id": "sucursal incorrecta",
    }

    return searchColumsInJson(row, columns)

def searchColumsInJson(row, columns):
    val = ""
    for key, column in columns.items():
        if not row.get(key):
            val += f" {column}, "

    return val


def customerData(context, row, new_row, customer_entity):
    with SessionManager() as session_manager:
        cat_repository = CatalogsRepository(session_manager=session_manager)
        logger.info(f"request_id: {context.get('request_id')} - Datos cliente {customer_entity}")

        _set_basic_customer_data(row, new_row, customer_entity)
        
        if _is_public_customer(customer_entity.rfc):
            _process_public_customer(context, row, new_row, customer_entity, cat_repository)
        else:
            _process_private_customer(new_row, customer_entity)
        
        _set_common_address_data(new_row, customer_entity)

    return row, new_row


def _set_basic_customer_data(row, new_row, customer_entity):
    row["customer_id"] = customer_entity.customer_id
    row["customer_name_id"] = customer_entity.customer_name_id
    row["customer_address_id"] = customer_entity.customer_address_id
    row["cat_regimenfiscal_sat_id"] = customer_entity.cat_regimenfiscal_sat_id
    
    fixed_data = new_row["invoice_fixed_data"]
    fixed_data["customer_id"] = customer_entity.customer_id
    fixed_data["customer_name_id"] = customer_entity.customer_name_id
    fixed_data["customer_address_id"] = customer_entity.customer_address_id
    fixed_data["cat_regimenfiscal_sat_id"] = customer_entity.cat_regimenfiscal_sat_id
    fixed_data["regimen_fiscal_value"] = customer_entity.regimenfiscal_sat
    fixed_data["name"] = customer_entity.customer_name
    fixed_data["rfc"] = customer_entity.rfc
    fixed_data["short_name"] = customer_entity.clave_corta
    fixed_data["locality"] = customer_entity.locality
    fixed_data["cie_sap"] = getattr(customer_entity, "cie_sap", "") or ""
    fixed_data["borough"] = customer_entity.borough
    fixed_data["state"] = customer_entity.state
    fixed_data["street"] = customer_entity.street
    fixed_data["neighborhood"] = customer_entity.neighborhood
    fixed_data["usocfdi_sat"] = row.get("usocfdi_sat")


def _is_public_customer(rfc):
    return rfc in rfc_public


def _process_public_customer(context, row, new_row, customer_entity, cat_repository):
    _initialize_general_public_data(new_row)
    _set_public_customer_zip_code(new_row)
    
    if row.get("gp_periodicidad_sat"):
        _process_periodicidad_data(context, row, new_row, customer_entity, cat_repository)
    
    _process_meses_data(row, new_row, customer_entity, cat_repository)
    _finalize_public_customer_data(new_row, customer_entity, row)


def _initialize_general_public_data(new_row):
    new_row['general_public']['perioricidad_value'] = ''
    new_row['general_public']['meses_value'] = ''
    new_row['general_public']['year'] = ''


def _set_public_customer_zip_code(new_row):
    new_row["invoice_fixed_data"]["cp"] = new_row.get("zip_code_company") if new_row.get("zip_code_company") else ""


def _process_periodicidad_data(context, row, new_row, customer_entity, cat_repository):
    periodicidad_data = cat_repository.get_cat_periodicidad_data_by_periodicidad_sat(
        row["gp_periodicidad_sat"]
    )
    
    if customer_entity.rfc == 'XAXX010101000':
        _handle_periodicidad_for_xaxx(context, row, new_row, periodicidad_data)
    
    _set_regimen_fiscal_by_periodicidad(row, new_row)


def _handle_periodicidad_for_xaxx(context, row, new_row, periodicidad_data):
    if periodicidad_data:
        row["cat_periodicidad_sat_id"] = periodicidad_data.cat_periodicidad_sat_id
        new_row['general_public']['cat_periodicidad_sat_id'] = periodicidad_data.cat_periodicidad_sat_id
        new_row['general_public']['perioricidad_value'] = row.get("gp_periodicidad_sat")
    else:
        logger.info(f"request_id: {context.get('request_id')} - response: No hay datos para periodicidad")


def _set_regimen_fiscal_by_periodicidad(row, new_row):
    try:
        value = row.get("gp_periodicidad_sat", "")
        if _is_incorporacion_fiscal_value(value):
            _set_incorporacion_fiscal(row, new_row)
        else:
            _set_sin_obligaciones_fiscales(row, new_row)
    except ValueError:
        logger.warning(f"Valor no válido en gp_periodicidad_sat: {row.get('gp_periodicidad_sat')}")


def _is_incorporacion_fiscal_value(value):
    return str(value).isdigit() and int(value) == 5 or "5" in str(value)


def _set_incorporacion_fiscal(row, new_row):
    new_row["invoice_fixed_data"]["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.INCORPORACIÓN_FISCAL.value
    new_row["invoice_fixed_data"]["regimen_fiscal_value"] = "621"
    row["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.INCORPORACIÓN_FISCAL.value


def _set_sin_obligaciones_fiscales(row, new_row):
    new_row["invoice_fixed_data"]["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.SIN_OBLIGACIONES_FISCALES.value
    new_row["invoice_fixed_data"]["regimen_fiscal_value"] = "616"
    row["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.SIN_OBLIGACIONES_FISCALES.value


def _process_meses_data(row, new_row, customer_entity, cat_repository):
    if not (row.get("gp_meses_sat") and customer_entity.rfc == 'XAXX010101000'):
        return
        
    meses_data = cat_repository.get_cat_meses_data_by_meses_sat(row["gp_meses_sat"])
    if meses_data:
        row["cat_meses_sat_id"] = meses_data.cat_meses_sat_id
        new_row['general_public']['cat_meses_sat_id'] = meses_data.cat_meses_sat_id
        new_row['general_public']['meses_value'] = row.get("gp_meses_sat")


def _finalize_public_customer_data(new_row, customer_entity, row):
    new_row['general_public']['general_public_id'] = str(uuid7())
    
    if customer_entity.rfc == 'XAXX010101000':
        new_row['general_public']['year'] = row.get("gp_year")
        new_row['cat_metodopago_sat_id'] = PagosCopan.UNA_SOLA_EXHIBICION.value
        new_row['metodo_pago_value'] = "PUE"
    
    new_row['general_public']['document_id'] = new_row.get("invoice_id")
    new_row['general_public']['cat_document_type_id'] = CatDocumentTypes.FACTURA.value
    new_row["invoice_fixed_data"]["cat_usocfdi_sat_id"] = Usocfdi.SIN_EFECTOS_FISCALES.value
    row["cat_usocfdi_id"] = Usocfdi.SIN_EFECTOS_FISCALES.value
    new_row["invoice_fixed_data"]["usocfdi_sat"] = "S01"


def _process_private_customer(new_row, customer_entity):
    new_row["invoice_fixed_data"]["cp"] = customer_entity.zip_code


def _set_common_address_data(new_row, customer_entity):
    fixed_data = new_row["invoice_fixed_data"]
    fixed_data["outdoor_number"] = customer_entity.outdoor_number
    fixed_data["indoor_number"] = customer_entity.indoor_number
    fixed_data["country"] = customer_entity.country
    fixed_data["country_sat_key"] = customer_entity.sat_key
    fixed_data["domicilio"] = ""


def detailsData(detail, new_detail):
    discount = str(truncate(Decimal(detail.get("discount")), 6)) if Decimal(detail.get("discount", 0)) > 0 else "0"
    new_detail["invoice_detail_id"] = str(uuid7())
    new_detail["decimals"] = "4"
    new_detail["quantity"] = str(truncate(Decimal(detail.get("quantity")), 3))
    new_detail["clave_unidad_value"] = detail.get("claveunidad_sat")
    new_detail["discount"] = discount
    new_detail["producto_servicio_value"] = detail.get("cat_producto_servicio")
    new_detail["unit_price"] = str(truncate(Decimal(detail.get("unit_price")), 4))
    new_detail["description"] = detail.get("description") 
    new_detail["cuenta_predial_numero"] = detail.get("cuenta_predial_numero") or ""
    if detail.get("cost_center"):
        new_detail["cost_center"] = detail.get("cost_center")

    return new_detail

def calculateTotal(detail):

    quantity = Decimal(detail.get("quantity", 0))
    unit_price = Decimal(detail.get("unit_price", 0.0))
    discount = Decimal(detail.get("discount", 0.0))
    subtotal = (quantity * unit_price) - discount
    detail["subtotal"] = Decimal(truncate(subtotal, 6))

    return detail, subtotal, discount

def searchTasa(context, detail, new_detail):
    try:
        with SessionManager() as session_manager:
            error = ''
            whitehald_repository = CatTaxesRepository(model=None, session=session_manager)
            if detail.get("withheld_iva_tax_number") not in [None, "0", 0, ""] and detail.get("ieps_tax_number") not in [None, "0", 0, ""]:
                error = 'El concepto tiene IVA_IEPS Y TASAIVARETENIDO, '
            elif detail.get("withheld_iva_tax_number") not in [None, "0", 0, ""]:
                filter_tax = FilterInvoicesBatch(
                    subsidiary_id=Subsidiaries.NACIONAL.value,
                    cat_type_tax_id=Taxes.RETENIDO.value,
                    tax_number=detail["withheld_iva_tax_number"],
                )
                whitehald_result = whitehald_repository.get_tax_by_subsidiary(filter_tax)
                whitehald_data = transform_result(whitehald_result)
                if whitehald_data:
                    detail["withheld_iva_cat_taxes_id"] = whitehald_data["cat_tax_id"]
                    new_detail["withheld_iva_cat_taxes_id"] = whitehald_data["cat_tax_id"]
                    new_detail["iva_amount_withheld"] = detail.get("withheld_iva_tax_number")
                    detail["iva_amount_withheld"] = Decimal(detail.get("withheld_iva_tax_number", 0.0)) * detail["subtotal"]
                else:
                    error = (f"Tasa iva retenido no valido({detail.get('withheld_iva_tax_number')}), ")
                    logger.info(f"request_id: {context.get('request_id')} - response: Tasa iva retenido no valido")
            elif detail.get("ieps_tax_number") not in [None, "0", 0, ""]:
                filter_tax = FilterInvoicesBatch(
                    subsidiary_id=Subsidiaries.NACIONAL.value,
                    cat_type_tax_id=Taxes.IEPS.value,
                    tax_number=detail["ieps_tax_number"],
                )
                ieps_result = whitehald_repository.get_tax_by_subsidiary(filter_tax)
                ieps_data = transform_result(ieps_result)
                if ieps_data:
                    detail["ieps_cat_taxes_id"] = ieps_data["cat_tax_id"]
                    new_detail["ieps_cat_taxes_id"] = ieps_data["cat_tax_id"]
                    new_detail["ieps_amount"] = detail.get("ieps_tax_number")
                    detail["ieps_amount"] = Decimal(detail.get("ieps_tax_number", 0.0)) * detail["subtotal"]
                else:
                    error = (f"{error}Tasa IEPS no valido({detail.get('ieps_tax_number')}), ")
                    logger.info(f"request_id: {context.get('request_id')} - response: Tasa IEPS no valido")
    except Exception as e:
        logger.error(f"request_id: {context.get('request_id')} - response: {e}", exc_info=True, stack_info=True)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)
    
    return detail, new_detail, error
    
def dataInvoices(context, row, new_row):
    try:
        with SessionManager() as session_manager:
            repositories = _initialize_repositories(session_manager)
            _set_basic_row_data(new_row)
            
            _process_tax_data(context, row, new_row, repositories)
            _process_payment_method_data(row, new_row, repositories)
            _process_currency_data(row, new_row, repositories)
            _process_usocfdi_data(row, new_row, repositories)
            _process_invoice_classification_data(context, row, new_row, repositories)
            _process_payment_invoice_data(row, new_row, repositories)
        
    except Exception as e:
        logger.error(e, exc_info=True, stack_info=True)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)

    return row, new_row


def _initialize_repositories(session_manager):
    return {
        'repository': BaseRepository(model=None, session=session_manager.session),
        'cat_tax_repository': CatTaxesRepository(model=None, session=session_manager),
        'cat_invoice_type_repository': CatInvoiceSubTypesRepository(model=None, session=session_manager),
        'cat_invoice_operation_repository': CatInvoiceOperationClassRepository(model=None, session=session_manager),
        'usocfdi_repository': Cat_usocfdi_filter_tax_regime_repository(session_manager=session_manager),
        'cat_repository': CatalogsRepository(session_manager=session_manager)
    }


def _set_basic_row_data(new_row):
    new_row.update({
        'cost_center': new_row.get("cost_center", "") or "",
        "serie_value": new_row.get("serie_short_name", "") or "",
    })


def _process_tax_data(context, row, new_row, repositories):
    if not row.get("iva_tax_number"):
        return
        
    filter_tax = FilterInvoicesBatch(
        subsidiary_id=Subsidiaries.NACIONAL.value,
        cat_type_tax_id=Taxes.IVA.value,
        tax_number=row["iva_tax_number"],
    )
    
    iva_result = repositories['cat_tax_repository'].get_tax_by_subsidiary(filter_tax)
    iva_data = transform_result(iva_result)
    
    if iva_data:
        _set_tax_data(row, new_row, iva_data)
    else:
        logger.info(f"request_id: {context.get('request_id')} - response: No hay datos para IVA")


def _set_tax_data(row, new_row, iva_data):
    row["iva_cat_taxes_id"] = iva_data["cat_tax_id"]
    new_row.update({
        "iva_cat_taxes_id": iva_data["cat_tax_id"],
        "IVA": str(iva_data["tax_percentage"]),
        "tax_value": str(iva_data["tax_percentage"]),
        "tax_number": str(iva_data["tax_number"]),
        "objeto_impuesto": iva_data["objeto_impuesto"],
    })


def _process_payment_method_data(row, new_row, repositories):
    if not row.get("metodopago_short_name"):
        return
        
    metodoPago_data = repositories['repository'].find_by_short_name(
        CatMetodoPagoSat, row["metodopago_short_name"]
    )
    
    if metodoPago_data:
        row["cat_metodopago_sat_id"] = metodoPago_data.cat_metodopago_sat_id
        new_row["cat_metodopago_sat_id"] = metodoPago_data.cat_metodopago_sat_id
        new_row["metodo_pago_value"] = metodoPago_data.short_name


def _process_currency_data(row, new_row, repositories):
    if not row.get("moneda_short_name"):
        return
        
    moneda_data = repositories['repository'].find_by_short_name(
        CatMonedaSat, row["moneda_short_name"]
    )
    
    if moneda_data:
        row["cat_moneda_sat_id"] = moneda_data.cat_moneda_sat_id
        new_row["cat_moneda_sat_id"] = moneda_data.cat_moneda_sat_id
        new_row["moneda_value"] = row.get("moneda_short_name")


def _process_usocfdi_data(row, new_row, repositories):
    if not row.get("usocfdi_sat"):
        return
        
    usocfdi_data = repositories['usocfdi_repository'].get_usocfdi_data_by_usocfdi(
        row["usocfdi_sat"]
    )
    
    if usocfdi_data:
        row["cat_usocfdi_id"] = usocfdi_data.cat_usocfdi_sat_id
        new_row["invoice_fixed_data"]["cat_usocfdi_sat_id"] = usocfdi_data.cat_usocfdi_sat_id


def _process_invoice_classification_data(context, row, new_row, repositories):
    if not row.get("invoice_type_short_name"):
        return
        
    typeInvoice_data = repositories['repository'].find_by_short_name(
        CatInvoicingTypes, row["invoice_type_short_name"]
    )
    
    if not typeInvoice_data.cat_invoice_type_id:
        logger.info(f" request_id: {context.get('request_id')} - response: No se encontro tipo de factura")
        return
        
    _set_invoice_type_data(row, new_row, typeInvoice_data)
    _process_invoice_subcategory_data(context, row, new_row, repositories)


def _set_invoice_type_data(row, new_row, typeInvoice_data):
    row["cat_invoice_type_id"] = typeInvoice_data.cat_invoice_type_id
    new_row["invoice_classification"]["cat_invoice_type_id"] = typeInvoice_data.cat_invoice_type_id


def _process_invoice_subcategory_data(context, row, new_row, repositories):
    if not row.get("invoice_subcat_short_name"):
        return
        
    filter_subType = FilterInvoicesBatch(
        cat_invoice_type_id=row["cat_invoice_type_id"],
        short_name=row["invoice_subcat_short_name"],
    )
    
    subType_result = repositories['cat_invoice_type_repository'].get_invoice_type_by_filters(filter_subType)
    subType_data = transform_result(subType_result)
    
    if not subType_data:
        logger.info(f"request_id: {context.get('request_id')} - response: No se encontro subtipo de factura")
        return
        
    _set_invoice_subcategory_data(row, new_row, subType_data)
    _process_invoice_operation_class_data(context, row, new_row, repositories)


def _set_invoice_subcategory_data(row, new_row, subType_data):
    row["cat_invoice_subcategory_id"] = subType_data["cat_invoice_subcategory_id"]
    new_row["invoice_classification"]["cat_invoice_subcategory_id"] = subType_data["cat_invoice_subcategory_id"]


def _process_invoice_operation_class_data(context, row, new_row, repositories):
    if not row.get("invoice_oper_class_short_name"):
        return
        
    filter_operation = FilterInvoicesBatch(
        cat_invoice_subcategory_id=row["cat_invoice_subcategory_id"],
        short_name=row["invoice_oper_class_short_name"],
    )
    
    operation_result = repositories['cat_invoice_operation_repository'].get_invoice_opration_class_by_filters(filter_operation)
    operation_data = transform_result(operation_result)
    
    if operation_data:
        _set_invoice_operation_class_data(row, new_row, operation_data)
    else:
        logger.info(f"request_id: {context.get('request_id')} - response: No se encontro opration class")


def _set_invoice_operation_class_data(row, new_row, operation_data):
    row["cat_invoice_operation_class_id"] = operation_data["cat_invoice_operation_class_id"]
    new_row["invoice_classification"]["cat_invoice_operation_class_id"] = operation_data["cat_invoice_operation_class_id"]


def _process_payment_invoice_data(row, new_row, repositories):
    if not row.get("payment_invoice_name"):
        return
        
    paymentInvoice_data = repositories['repository'].find_data_by_name(
        CatPaymentInvoice, row["payment_invoice_name"]
    )
    
    if paymentInvoice_data.cat_payment_invoice_id:
        row["cat_payment_invoice_id"] = paymentInvoice_data.cat_payment_invoice_id
        new_row["invoice_classification"]["cat_payment_invoice_id"] = paymentInvoice_data.cat_payment_invoice_id


def customerCompany(context, row, new_row):
    try:
        with SessionManager() as session_manager:
            repositories = _initialize_customer_company_repositories(session_manager)
            error_accumulator = []
            
            company_error = _process_company_data(context, row, new_row, repositories)
            error_accumulator.append(company_error)
            
            customer_error = _process_customer_data(context, row, new_row, repositories)
            error_accumulator.append(customer_error)
            
            payment_error = _process_payment_form_data(row, new_row, repositories)
            error_accumulator.append(payment_error)
            
            final_error = "".join(filter(None, error_accumulator))
            
    except Exception as e:
        logger.error(e, exc_info=True, stack_info=True)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)

    return row, new_row, final_error


def _initialize_customer_company_repositories(session_manager):
    return {
        'company_repository': CompanyRepository(model=None, session=session_manager),
        'customer_repository': CustomerRepository(session_manager=session_manager),
        'cat_repository': CatalogsRepository(session_manager=session_manager)
    }


def _process_company_data(context, row, new_row, repositories):
    if not _has_required_company_fields(row):
        return "Falta RI y/o área de negocio, "
    
    filter_company = _create_company_filter(row)
    company_data = repositories['company_repository'].get_company_by_invoice_batch(filter_company)
    logger.info(f"request_id: {context.get('request_id')} - Datos de compañia: {company_data}")
    
    if not company_data:
        return "No se encontró compañia y/o área de negocio y/o serie, "
    
    return _handle_company_data_result(company_data, row, new_row)


def _has_required_company_fields(row):
    return row.get("ri") and row.get("business_area_short_name")


def _create_company_filter(row):
    return FilterInvoicesBatch(
        short_name=row.get("business_area_short_name", ""),
        cat_series=row.get("serie_short_name", "") or "",
        ri=row.get("ri", ""),
    )


def _handle_company_data_result(company_data, row, new_row):
    if not _is_valid_company_data(company_data):
        return str(company_data)
    
    _set_company_data(company_data, row, new_row)
    validation_error = validateCompany(new_row)
    return validation_error


def _is_valid_company_data(company_data):
    return isinstance(company_data, dict) and company_data.get("company_id", "")


def _set_company_data(company_data, row, new_row):
    row["company_id"] = company_data.get("company_id")
    row["cat_serie_id"] = company_data.get("cat_serie_id")
    row["business_area_id"] = company_data.get("business_area_id")
    
    new_row["company_id"] = company_data.get("company_id")
    new_row["ri"] = company_data.get("ri")
    new_row["cat_serie_id"] = company_data.get("cat_serie_id")
    new_row["business_area_id"] = company_data.get("business_area_id")
    new_row["zip_code_company"] = company_data.get("zip_code")
    new_row["regimen_fiscal_emisor_value"] = company_data.get("regimen_fiscal")
    new_row["sender_address_id"] = company_data.get("sender_address_id") if company_data.get("sender_address_id") != "None" else ""


def _process_customer_data(context, row, new_row, repositories):
    if not row.get("customers_short_name"):
        return "Falta ID de cliente, "
    
    filter_customer = _create_customer_filter(row)
    customer_data = repositories['customer_repository'].get_customers_data_by_short_name(filter_customer)
    
    if not customer_data:
        logger.info(f"request_id: {context.get('request_id')} - response: No se encontró cliente")
        return " No se encontró cliente(Revisa ID, RFC o CP (columna A, B y W)), "
    
    return _handle_customer_data_result(context, row, new_row, customer_data)


def _create_customer_filter(row):
    return FilterInvoicesBatch(
        short_name=row["customers_short_name"],
        rfc=row["rfc"],
        cp=row.get("cp", "")
    )


def _handle_customer_data_result(context, row, new_row, customer_data):
    row, new_row = customerData(context, row, new_row, customer_data)
    
    new_row["invoice_fixed_data"], fixed_error = validateFixed(
        new_row.get("invoice_fixed_data", {})
    )
    
    error_accumulator = [fixed_error]
    
    if _is_general_public_customer(customer_data):
        gp_error = _validate_general_public_data(new_row)
        error_accumulator.append(gp_error)
    
    return "".join(filter(None, error_accumulator))


def _is_general_public_customer(customer_data):
    return customer_data.rfc == 'XAXX010101000'


def _validate_general_public_data(new_row):
    new_row["general_public"], gp_error = validateGp(
        new_row.get("general_public", {})
    )
    return gp_error


def _process_payment_form_data(row, new_row, repositories):
    _set_payment_form_for_ppd(row)
    
    if not row.get("formapago_sat"):
        return ""
    
    formaPago_data = repositories['cat_repository'].get_formapago_data_by_formapago_sat(
        row["formapago_sat"]
    )
    
    if formaPago_data:
        _set_payment_form_data(row, new_row, formaPago_data)
    
    return _validate_pue_payment_form(new_row)


def _set_payment_form_for_ppd(row):
    if row.get("metodo_pago_value") == "PPD":
        row["formapago_sat"] = "99"


def _set_payment_form_data(row, new_row, formaPago_data):
    row["cat_formapago_sat_id"] = formaPago_data.cat_formapago_sat_id
    new_row["cat_formapago_sat_id"] = formaPago_data.cat_formapago_sat_id
    new_row["forma_pago_value"] = formaPago_data.formapago_sat


def _validate_pue_payment_form(new_row):
    if _is_invalid_pue_payment_combination(new_row):
        return " Forma de pago 99 no es valida para facturas PUE, "
    return ""


def _is_invalid_pue_payment_combination(new_row):
    return (new_row.get("metodo_pago_value") == "PUE" and 
            new_row.get("forma_pago_value") == "99")

def get_clave_unidad(context, detail, new_detail):
    with SessionManager() as session_manager:
        cat_repository = CatalogsRepository(session_manager=session_manager)
    if detail.get("claveunidad_sat"):
        claveUnidad_data = cat_repository.get_clave_unidad_data_by_clave_unidad(
            detail["claveunidad_sat"]
        )
        if claveUnidad_data:
            detail["cat_claveunidad_sat_id"] = (
                claveUnidad_data.cat_claveunidad_sat_id
            )
            new_detail["cat_claveunidad_sat_id"] = (
                claveUnidad_data.cat_claveunidad_sat_id
            )
            new_detail["unidad_medida_m_u"] = (
                claveUnidad_data.description
            )
        else:
            logger.info(f"request_id: {context.get('request_id')} - response: No se encontro clave unidad")
    return detail, new_detail

def get_producto_servicio(context, detail, new_detail):
    with SessionManager() as session_manager:
        cat_repository = CatalogsRepository(session_manager=session_manager)
    if detail.get("cat_producto_servicio"):
        producto_data = cat_repository.get_productoServicio_data_by_productoServicio(
            detail["cat_producto_servicio"]
        )
        if producto_data:
            detail["cat_producto_servicio_id"] = (
                producto_data.cat_producto_servicio_id
            )
            new_detail["cat_producto_servicio_id"] = (
                producto_data.cat_producto_servicio_id
            )
        else:
            logger.info(f"request_id: {context.get('request_id')} - response: No se encontro producto servicio")
    return detail, new_detail

def batch_details(context, row, new_row, error):
    subtotal = 0
    total_discount = 0
    iva_tax_number = Decimal(new_row.get("tax_number", 0.0))
    monto_retenido = Decimal(0.0)
    tasa = {"tasa": "", "value": ""}
    primerConcepto = True
    for detail in row.get("batchinvoicedetaildata", []):
        if detail:
            new_detail = {}
            msjErrorDetail = ""
            detail, new_detail = get_clave_unidad(context, detail, new_detail)
            detail, new_detail = get_producto_servicio(context, detail, new_detail)
            new_detail = detailsData(detail, new_detail)
            detail, new_detail, error= predial_and_description(detail, new_detail, error)
            new_detail["objeto_impuesto"] = new_row["objeto_impuesto"]
            try:
                (
                    detail, tasa, monto_retenido, new_detail,
                    error, msjErrorDetail, subtotal, total_discount,
                ) = calculate_tax(
                    context, row, detail, new_detail, tasa, primerConcepto,
                    iva_tax_number, subtotal, total_discount, monto_retenido, error, msjErrorDetail
                )
            except ValueError as e:
                logger.error(f"Error al desempaquetar calculate_tax: {e}")
                error = f"{error} Error en cálculo de impuestos, "

            new_detail, msjValidate = validateDetail(new_detail)
            msjErrorDetail = f"{msjErrorDetail}{msjValidate}"
            error = f"{error}{msjValidate}"
            if msjErrorDetail == "":
                detail["process_type"] = 2
            else:
                detail["process_type"] = 3
            primerConcepto = False
            new_row = dict(new_row)
            new_row["invoice_details"].append(new_detail)
            invoices_batch_detail = InvoicesBatchDetail(**detail)
    with SessionManager() as session_manager:
        for detail in row.get("batchinvoicedetaildata", []):
            if detail:
                new_detail = {}
                msjErrorDetail = ""
                detail, new_detail = get_clave_unidad(context, detail, new_detail)
                detail, new_detail = get_producto_servicio(context, detail, new_detail)
                new_detail = detailsData(detail, new_detail)
                detail, new_detail, error= predial_and_description(detail, new_detail, error)
                new_detail["objeto_impuesto"] = new_row["objeto_impuesto"]
                try:
                    (
                        detail, tasa, monto_retenido, new_detail,
                        error, msjErrorDetail, subtotal, total_discount,
                    ) = calculate_tax(
                        context, row, detail, new_detail, tasa, primerConcepto,
                        iva_tax_number, subtotal, total_discount, monto_retenido, error, msjErrorDetail
                    )
                except ValueError as e:
                    logger.error(f"Error al desempaquetar calculate_tax: {e}")
                    error = f"{error} Error en cálculo de impuestos, "

                new_detail, msjValidate = validateDetail(new_detail)
                msjErrorDetail = f"{msjErrorDetail}{msjValidate}"
                error = f"{error}{msjValidate}"
                if msjErrorDetail == "":
                    detail["process_type"] = 2
                else:
                    detail["process_type"] = 3
                primerConcepto = False
                new_row = dict(new_row)
                new_row["invoice_details"].append(new_detail)
                invoices_batch_detail = InvoicesBatchDetail(**detail)
                session_manager.session.merge(invoices_batch_detail)
    new_row["subTotal"] = str(truncate(subtotal, 6))
    ivaAmount = subtotal * iva_tax_number
    new_row["total"] = str(truncate((subtotal + ivaAmount - monto_retenido), 6))
    new_row["discount"] = str(total_discount)

    return row, new_row, error

def predial_and_description(detail, new_detail, error):
    predial = new_detail.get("cuenta_predial_numero")
    if predial and not str(predial).strip().isdigit():
        error = f"{error}Cuenta predial(Columna AC) debe ser numerico, "
    if len(detail.get("description", "")) > 1000:
        msjErrorDetail = "La descripcion del concepto supera 1,000 caracteres, "
        if msjErrorDetail not in error:
            error = f"{error}{msjErrorDetail}"

    return detail, new_detail, error

def calculate_tax(context, row, detail, new_detail, tasa, primerConcepto, 
        iva_tax_number, subtotal, total_discount, monto_retenido, error, msjErrorDetail
    ):
    detail, subtotalDetail, discount = calculateTotal(detail)
    monto_retenido_detail = Decimal(0.0)
    msjErrorTasa = ''
    ieps_tax_number = detail.get("ieps_tax_number")
    detail["ieps_tax_number"] = ieps_tax_number if ieps_tax_number else row.get("ieps_tax_number", 0)
    if detail.get("withheld_iva_tax_number") or detail.get("ieps_tax_number") or tasa.get("tasa"):
        newTasa = "IEPS" if detail.get("ieps_tax_number") else "IVA RETENIDO"
        if not tasa.get("tasa", ""):
            tasa["tasa"] = newTasa
            tasa["value"] = detail.get("ieps_tax_number") if detail.get("ieps_tax_number") else detail.get("withheld_iva_tax_number")
            msjErrorTasa = "No se le asigno TASA a todos los conceptos, " if not primerConcepto and tasa.get("tasa") == "IEPS" else ""
        if (detail.get("withheld_iva_tax_number") and detail.get("ieps_tax_number")):
            msjErrorTasa = "La facura tiene IVA_IEPS y TASAIVARETENIDO, "
        elif tasa.get("tasa", "") != newTasa:
            msjErrorTasa = f"Los valores TASA {tasa.get('tasa')} de conceptos no coiciden, "
        elif (((Decimal(detail.get("ieps_tax_number", 0.0)) == Decimal(row.get("ieps_tax_number", detail.get("ieps_tax_number", 0.0))) ) 
          and Decimal(tasa.get("value", 0.0)) == Decimal(detail.get("ieps_tax_number", 0.0))) 
          or detail.get("withheld_iva_tax_number", "")
        ):
            detail, new_detail, msjErrorTasa2 = searchTasa(context, detail, new_detail)
            msjErrorTasa = msjErrorTasa2 if not msjErrorTasa else msjErrorTasa
        else:
            msjErrorTasa = f"Hay varios valores para TASA {tasa.get('tasa')}, "
        monto_retenido += Decimal(detail.get("iva_amount_withheld", 0.0))
    if msjErrorTasa and msjErrorTasa not in error:
        msjErrorDetail = msjErrorTasa
        error = f"{error}{msjErrorDetail}"
    if detail.get("local_tax_factor") or detail.get("local_tax_type") or detail.get("local_tax_fee"):
        new_detail, msjErrorTax = retainedLocalDetail(detail, new_detail)
        msjErrorDetail = f"{msjErrorDetail}{msjErrorTax}"
        error = f"{error}{msjErrorTax}"
    detail["iva_amount"] = detail["subtotal"] * iva_tax_number
    detail["total"] = detail["subtotal"] + detail["iva_amount"] - monto_retenido_detail
    subtotal += subtotalDetail - discount
    total_discount += discount

    return detail, tasa, monto_retenido, new_detail, error, msjErrorDetail, subtotal, total_discount

def other_validations(context, row, new_row, error):
    msjError = ''
    new_row["invoice_classification"], msjError = (
        validateClassification(
            new_row.get("invoice_classification", {})
        )
    )
    error = (f"{error}{msjError}")
    row, new_row, error = get_moneda(row, new_row, error)
    row, new_row, error = validations_for_details(context, row, new_row, error)
    msjError = setTypeProcess(new_row)
    error = (f"{error}{msjError}")
    typeProcess = 2 if error == "" else 3
    row["process_type"] = typeProcess

    return row, new_row, error, typeProcess

def get_moneda(row, new_row, error):
    if row.get("moneda_short_name", "") and row.get("moneda_short_name", "").upper() != "MXN":
        msjError = ( "" 
            if Decimal(row.get("exchange_rate", "0")) > 0 and 
            Decimal(row.get("exchange_rate", "0")) != Decimal(1)
            else "El valor del tipo de cambio es incorrecto para la moneda, ")
        error = (f"{error}{msjError}")
    elif Decimal(row.get("exchange_rate", "0")) != 1:
        new_row["exchange_rate"] = "1"
        row["exchange_rate"] = "1"

    return row, new_row, error

def validations_for_details(context, row, new_row, error):
    if row.get("related_invoice"):
        row, new_row, msjError = getRelatedInvoice(context, row, new_row)
        error = (f"{error}{msjError}")
    if row.get("contract_short_name") and row.get("customer_id"):
        row, new_row, msjError = getContracts(context, row, new_row)
        error = (f"{error}{msjError}")
    if row.get("amount_retained") and row.get("amount_retained") != "0":
        row, new_row, msjError = getRetained(row, new_row)
        error = (f"{error}{msjError}")
    if len(row.get("observations", "")) > 250:
        error = f"{error}La observacion de factura supera 250 caracteres, "
    
    return row, new_row, error

def transform_result(results):
    result_list = [
        replace_to_str({column: getattr(result, column) for column in result._fields})
        for result in results
    ]

    return next(iter(result_list), None)


def is_valid_variable(value):
    if value is None:
        return False
    if isinstance(value, (str, list, dict)):
        if isinstance(value, str):
            return value.strip().lower() not in ("", "none", "null")
        return len(value) > 0
    return True

def getContracts(context, row, new_row):
    with SessionManager() as session_manager:
        contract_repository = ContractRepository(session_manager=session_manager)
        amount_to_bill = new_row.get("subTotal")
        releasable_amount = 0
        if (row.get("customer_integration_id", "")):
            filter_contract = FilterContract(customer_integration_id=row.get("customer_integration_id"),short_name=row.get("contract_short_name"))
        else:
            filter_contract = FilterContract(customer_id=row.get("customer_id"),short_name=row.get("contract_short_name"))
        contract_id = contract_repository.search_contract_for_batch(filter_contract)
        val = ""
        if contract_id:
            contract = {}
            related_document = new_row.get("related_cfdis", [])[0].get("related_document_id", None) if new_row.get("related_cfdis", []) else None
            if related_document and int(row.get("tiporelacion_sat", 0)) == 4:
                contract_repository = ContractRepository(session_manager)
                releasable_amount = contract_repository.get_releasable_subtotal_contract_by_id([related_document], contract_id)
            row["contract_id"] = contract_id
            contract["contract_invoice_id"] = str(uuid7())
            contract["invoice_id"] = new_row.get("invoice_id")
            contract["contract_id"] = contract_id
            contract["amount_to_bill"] = amount_to_bill
            contract["percentage"] = "100"
            contract["total_amount"] = new_row.get("total")
            contract["object_status_id"] = Generico.ACTIVO.value
            available_to_bill, failed_contract_name = (
                validate_balance_contract(
                    contract_id, amount_to_bill, session_manager, releasable_amount
                )
            )
            if available_to_bill:
                new_row["contracts"].append(contract)
            else:
                logger.info(f"request_id: {context.get('request_id')} - Contrato ({failed_contract_name}) sin saldo suficiente")
                val = " (contrato sin saldo), "
        else:
            logger.info(f"request_id: {context.get('request_id')} - response: No se encontró contrato")
            val = " (No se encontró contrato), "

        return row, new_row, val

def getRetained(row, new_row):
    error = ""
    retained = new_row.get("amount_retained")
    if retained.isdigit() and 0 < int(retained) <= 100:
        new_row.setdefault("import_retained", {})
        new_row["import_retained"]["amount_retained"] = retained
        new_row["import_retained"]["type_retained"] = "PORCENTAJE"
    else:
        error = "TASA_RETENCION no es valido, "
    
    return row, new_row, error
        
def getRelatedInvoice(context, row, new_row):
    with SessionManager() as session_manager:
        error = ""
        postmark_repository = ElectronicPostmarkRepository(session_manager=session_manager)
        cat_repository = CatalogsRepository(session_manager=session_manager)
        related_data = postmark_repository.get_customer_from_electronic_postmark(row.get("related_invoice"), CatDocumentTypes.FACTURA.value)
        if related_data and row.get("customer_id") and str(related_data.customer_id) == str(row.get("customer_id")):
            tiporelacion_data = cat_repository.get_tiporelacion_by_tiporelacion_sat(
                row.get("tiporelacion_sat")
            )
            if tiporelacion_data and int(row.get("tiporelacion_sat")) != 1:
                new_relation = {}
                new_relation["cfdi_relationship_id"] = str(uuid7())
                new_relation["cat_tiporelacion_sat_id"] = str(tiporelacion_data.cat_tiporelacion_sat_id)
                new_relation["clave_tipo_relacion_sat"] = row.get("tiporelacion_sat")
                new_relation["uuid_postmark_related"] = row.get("related_invoice")
                new_relation["related_document_id"] = related_data.cfdi_id
                new_relation["cat_document_type_id"] = CatDocumentTypes.FACTURA.value
                new_relation["is_cancellation"] = int(row.get("tiporelacion_sat")) != 7
                new_row["related_cfdis"].append(new_relation)
            else:
                error = "El Tipo de relación de factura no existe, "
        else:
            error = "Cliente de factura a relacionar no es el mismo cliente a facturar, "
    
    return row, new_row, error
    
def truncate(value, n):
    '''Truncates/pads a Decimal value to n decimal places without rounding'''
    if not isinstance(value, Decimal):
        value = Decimal(str(value)) 
    quantize_str = '1.' + '0' * n 
    return value.quantize(Decimal(quantize_str), rounding=ROUND_DOWN)
