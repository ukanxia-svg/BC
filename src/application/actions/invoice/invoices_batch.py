import json
import re
from result import Err
from application.actions.custom_action import register_action
from domain.utils.constants import Features
from infrastructure.session_manager import SessionManager
from application.actions.invoice.invoice_batch_build import invoices_batch_create_build
from domain.repositories.invoice.batch_repository import InvoiceBatchRepository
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
        request_id = context.get('request_id')
        email = context.get('email', "")
        normalized_data = _prepare_normalized_data(data)
        with SessionManager() as session_manager:
            batch_repo = InvoiceBatchRepository(session_manager=session_manager, request_id=request_id)
        if not normalized_data:
            return batch_repo._handle_final_response([], normalized_data, email)
        
        errors = batch_repo._process_batch_data(normalized_data, email)
        return batch_repo._handle_final_response(errors, normalized_data, email)
        
    except Exception as e:
        return _handle_database_error(e)

def _prepare_normalized_data(data):
    data_dict = json.loads(json.dumps(data))
    return normalize_keys(data_dict)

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

def _handle_database_error(e):
    error_message = str(e)
    match = re.search(r'\(psycopg2\.errors\.[A-Za-z]+\) (.+)', error_message)
    
    if match:
        error_message = match.group(1)
    else:
        error_message = "Algunos datos no son correctos"
    
    logger.error(error_message, exc_info=True, stack_info=True)
    return Err(f"Error: {error_message}")