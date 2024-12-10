import json
import pendulum
import copy
import uuid

from result import Err, Ok
from sqlalchemy import null
from application.actions.custom_action import register_action
from domain.utils.response_message import OkMessage
from domain.utils.constants import Subsidiaries , TZ, ErrorCode
from domain.entities.invoice.invoices_batch import InvoicesBatch, InvoicesBatchDetail
from domain.utils.status_enums import DocumentTypes, Generico, Taxes
from uuid_extensions import uuid7
from infrastructure.session_manager import SessionManager

import re
from domain.repositories.base_repository import BaseRepository
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.repositories.catalogs.cat_invoice_subcategories_repository import CatInvoiceSubTypesRepository
from domain.repositories.catalogs.cat_invoice_operation_class_repository import CatInvoiceOperationClassRepository
from domain.repositories.companies.company import CompanyRepository
from domain.repositories.catalogs.cat_usocfdi_filter_tax_regime import Cat_usocfdi_filter_tax_regime_repository
from domain.repositories.catalogs.catalogs_repository import CatalogsRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_meses_sat import CatMesesSat
from domain.entities.catalogs.cat_periodicidad_sat import CatPeriodicidadSat
from domain.entities.customers.customers import Customers
from domain.entities.customers.customers_integration import CustomersIntegration
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.companies.company import Company
from domain.entities.catalogs.business_areas import BusinessAreas
from domain.entities.filter import FilterInvoicesBatch
from application.actions.invoice.invoice import invoice_created

import logging
logger = logging.getLogger(__name__)

@register_action("billing-collect.invoices-batch.create.in")
def invoices_batch_create(data, context):
    try:
        with SessionManager() as session_manager:
            session = context.get("session")
            data_dict = json.loads(json.dumps(data))
            normalized_data = normalize_keys(data_dict)
            invoices_batch_data = InvoicesBatch(**normalized_data )
            object_status_id = Generico.ACTIVO.value
            subsidiary_id = Subsidiaries.NACIONAL.value
            errors = []

            if normalized_data:
                created_at = pendulum.now(tz=TZ)
                created_by = context["email"]
                date_batch =  pendulum.now(TZ).start_of('day')

                for row in normalized_data.get('data', []):
                    if row:
                        newUuid = uuid7()
                        try:
                            row["invoice_batch_id"] = newUuid
                            row["object_status_id"] = object_status_id
                            row["tipo_proceso"] = 1 if row.get('cc') else 0
                            row["created_at"] = created_at
                            row["date_batch"] = date_batch
                            row["created_by"] = created_by
                            row["subsidiary_id"] = subsidiary_id
                            invoices_batch_data = InvoicesBatch(**row )
                            # session_manager.session.add(invoices_batch_data)
                        except Exception as e:
                            errors.append(f"Error al procesar batch: {str(e)}")
                            continue
                        for detail in row.get('batchinvoicedetaildata', []):
                            if detail:
                                try:
                                    detail["invoice_batch_detail_id"] = uuid7()
                                    detail["invoice_batch_id"] = newUuid
                                    detail["created_at"] = created_at
                                    detail["created_by"] = created_by
                                    invoices_batch_detail = InvoicesBatchDetail(**detail )
                                    # session_manager.session.add(invoices_batch_detail)
                                except Exception as e:
                                    errors.append(f"Error al procesar batch: {str(e)}")
                                    continue

            # session_manager.session.commit()
    except Exception as e:
        session_manager.session.rollback()
        errors.append(f"Error al guardar en la base de datos: {str(e)}")
        return Err(f"Unexpected error: {str(e)}")
    
    if errors:
        return Err(errors, details=errors)

    #print(json.dumps(normalized_data, indent=4, default=str))
    response = invoice_batch_get_ids(normalized_data, context)

    if isinstance(response, Ok):
        print("Success:", response.value)
        return Ok(response.value)
    elif isinstance(response, Err):
        return Err(f"Error occurred: {response.value}")
    else:
        return Err("Finish: Unexpected response type")

def normalize_keys(data):
    """
    Convierte las claves de un diccionario o lista de diccionarios de camelCase/mayúsculas a snake_case,
    y maneja casos especiales como `ID -> id_cte`.
    """
    import re

    # Mapeo de claves específicas
    special_keys = {
        "ID": "id_cte",
        "CUENTAMAYOR": "cuenta_mayor",
        "CUENTAPREDIAL": "cuenta_predial",
        "TASA_IVA": "tasa_iva",
        "FORMA": "forma_pago",
        "RI": "ri",
        "TASAIVARETENIDO": "tasa_iva_retenido",
        "TIPOCAMBIO": "tipo_cambio",
        "TIPOINGRESO": "tipo_ingreso",
        "TIPOFACT": "tipo_facturacion",
        "TIPORELACION": "tipo_relacion",
        "SUBTIPOFACT": "subtipo_facturacion",
        "CLASEOPERACION": "clase_operacion",
        "SOLICITAFACT": "solicita_factura",
        "USO": "uso_cfdi",
        "MPAGO": "metodo_pago",
        "NUMREGIDTRIB": "num_reg_id_trib",
        "RAZON_CA": "razon_social_ca",
        "REFCLIENTE": "referencia_cliente",
        "REGIMEN_CA": "regimen_fiscal_ca",
        "SERIALNUMBER": "serial_number",
        "PRECIOUNITARIO": "precio_unitario",
        "UUID": "invoice_relacionada",
    }

    def to_snake_case(key):
        """Convierte una clave en formato camelCase o PascalCase a snake_case."""
        return re.sub(r"(?<!^)(?=[A-Z])", "", key).lower()

    def normalize(item):
        """Normaliza un solo objeto o lista de objetos."""
        if isinstance(item, dict):
            # Normaliza claves y valores de un diccionario
            return {
                special_keys.get(k, to_snake_case(k)): normalize(v) for k, v in item.items()
            }
        elif isinstance(item, list):
            # Normaliza cada elemento de una lista
            return [normalize(i) for i in item]
        else:
            # Deja valores escalares sin cambios
            return item
        
    return normalize(data)

def invoice_batch_get_ids(data, context):

    tipoProceso = 1

    json_invoices = {}
    json_invoices.setdefault('invoice', [])

    try:
        with SessionManager() as session_manager:
            repository = BaseRepository(model=None, session=session_manager.session)

            cat_tax_repository = CatTaxesRepository(model=None, session=session_manager)
            cat_invoice_type_repository = CatInvoiceSubTypesRepository(model=None, session=session_manager)
            cat_invoice_operation_repository = CatInvoiceOperationClassRepository(model=None, session=session_manager)
            usocfdi_repository = Cat_usocfdi_filter_tax_regime_repository(session_manager=session_manager)
            company_repository = CompanyRepository(model=None, session=session_manager)
            customer_repository = CustomerRepository(session_manager=session_manager)
            cat_repository = CatalogsRepository(session_manager=session_manager)

            for row in data.get('data', []):
                if row and row.get('cc'):
                    tipoProceso = 1
                    new_row = copy.deepcopy(row)
                    new_row.pop('batchinvoicedetaildata', None)
                    new_row.setdefault('invoice_details', [])
                    new_row.setdefault('invoice_fixed_data', {})
                    new_row.setdefault('invoice_classification', {})
                    new_row.setdefault('general_public', {})
                    new_row.setdefault('related_cfdis', {})
                    new_row["invoice_id"] = uuid7()
                    new_row["invoice_fixed_data"]["invoice_fixed_data_id"] = uuid7()
                    new_row["invoice_fixed_data"]["invoice_id"] = new_row.get('invoice_id')
                    new_row["invoice_classification"]["invoice_classification_id"] = uuid7()
                    new_row["show_address_pdf"] = False
                    new_row["manual_send"] = True
                    new_row["sender_address_id"] = '31'
                    objeto_impuesto = ''
                    if row.get('tasa_iva'):
                        filter_tax = FilterInvoicesBatch(
                            subsidiary_id=Subsidiaries.NACIONAL.value,
                            cat_type_tax_id=Taxes.IVA.value,
                            tax_number=row['tasa_iva']
                        )

                        iva_entity = cat_tax_repository.get_tax_by_subsidiary(filter_tax)
                        if (iva_entity):
                            row['iva_cat_taxes_id'] = iva_entity[0]
                            new_row['iva_cat_taxes_id'] = iva_entity[0]
                            if len(iva_entity) > 3:
                                new_row['IVA'] = iva_entity[3]
                                new_row['tax_value'] = iva_entity[2]
                                objeto_impuesto = iva_entity[8]
                        else:
                            tipoProceso = 3
                    else:
                        tipoProceso = 3
                    if row.get('metodo_pago'):
                        metodoPago_entity = repository.find_by_short_name(CatMetodoPagoSat, row['metodo_pago'])
                        if (metodoPago_entity):
                            row['cat_metodopago_sat_id'] = metodoPago_entity.cat_metodopago_sat_id
                            new_row['cat_metodopago_sat_id'] = metodoPago_entity.cat_metodopago_sat_id
                            new_row['metodo_pago_value'] = metodoPago_entity.metodopago_sat
                        else:
                            tipoProceso = 3
                    else:
                        tipoProceso = 3
                    if row.get('forma_pago'):
                        formaPago_entity = cat_repository.get_formapago_data_by_formapago_sat(row['forma_pago'])
                        if (formaPago_entity):
                            row['cat_formapago_sat_id'] = formaPago_entity.cat_formapago_sat_id
                            new_row['cat_formapago_sat_id'] = formaPago_entity.cat_formapago_sat_id
                            new_row['forma_pago_value'] = formaPago_entity.formapago_sat
                        else:
                            tipoProceso = 3
                    else:
                        tipoProceso = 3
                    if row.get('moneda'):
                        moneda_entity = repository.find_by_short_name(CatMonedaSat, row['moneda'])
                        if (moneda_entity):
                            row['cat_moneda_sat_id'] = moneda_entity.cat_moneda_sat_id
                            new_row['cat_moneda_sat_id'] = moneda_entity.cat_moneda_sat_id
                        else:
                            tipoProceso = 3
                    else:
                        tipoProceso = 3
                    if row.get('uso_cfdi'):
                        usocfdi_entity = usocfdi_repository.get_usocfdi_data_by_usocfdi(row['uso_cfdi'])
                        if (usocfdi_entity):
                            row['cat_usocfdi_sat_id'] = usocfdi_entity.cat_usocfdi_sat_id
                            new_row['invoice_fixed_data']['cat_usocfdi_sat_id'] = usocfdi_entity.cat_usocfdi_sat_id
                        else:
                            tipoProceso = 3
                    else:
                        tipoProceso = 3
                    if row.get('tipo_facturacion'):
                        typeInvoice_entity = repository.find_by_short_name(CatInvoicingTypes, row['tipo_facturacion'])
                        if (typeInvoice_entity.cat_invoice_type_id):
                            row['cat_invoice_type_id'] = typeInvoice_entity.cat_invoice_type_id
                            new_row['invoice_classification']['cat_invoice_type_id'] = typeInvoice_entity.cat_invoice_type_id
                            if row.get('subtipo_facturacion'):
                                filter_subType = FilterInvoicesBatch(
                                    cat_invoice_type_id=row['cat_invoice_type_id'],
                                    short_name= row['subtipo_facturacion']
                                )
                                subType_entity = cat_invoice_type_repository.get_invoice_type_by_filters(filter_subType)
                                if (subType_entity):

                                    row['cat_invoice_subcategory_id'] = subType_entity[0]
                                    new_row['invoice_classification']['cat_invoice_subcategory_id'] = subType_entity[0]

                                    if row.get('clase_operacion'):
                                        filter_operation = FilterInvoicesBatch(
                                            cat_invoice_subcategory_id=row['cat_invoice_subcategory_id'],
                                            short_name= row['clase_operacion']
                                        )
                                        operation_entity = cat_invoice_operation_repository.get_invoice_opration_class_by_filters(filter_operation)
                                        if (operation_entity):
                                            row['cat_invoice_operation_class_id'] = operation_entity[0]
                                        else:
                                            tipoProceso = 3
                                    else:
                                        tipoProceso = 3

                                else:
                                    tipoProceso = 3
                            else:
                                tipoProceso = 3
                        else:
                            tipoProceso = 3
                    else:
                        tipoProceso = 3
                    if row.get('tipo_ingreso'):
                        paymentInvoice_entity = repository.find_data_by_name(CatPaymentInvoice, row['tipo_ingreso'])
                        if (paymentInvoice_entity.cat_payment_invoice_id):
                            row['cat_payment_invoice_id'] = paymentInvoice_entity.cat_payment_invoice_id
                            new_row['invoice_classification']['cat_payment_invoice_id'] = paymentInvoice_entity.cat_payment_invoice_id
                        else:
                            tipoProceso = 3
                    else:
                        tipoProceso = 3

                    if row.get('id_cte'):
                        filter_customer = FilterInvoicesBatch(short_name=row['id_cte'])
                        customer_entity = customer_repository.get_customers_data_by_short_name(filter_customer)
                        if (customer_entity):
                            row['customer_id'] = customer_entity.customer_id
                            row['customer_integration_id'] = customer_entity.customer_integration_id
                            row['customer_name_id'] = customer_entity.customer_name_id
                            row['customer_address_id'] = customer_entity.customer_address_id
                            row['cat_regimenfiscal_sat_id'] = customer_entity.cat_regimenfiscal_sat_id
                            new_row['invoice_fixed_data']['customer_id'] = customer_entity.customer_id
                            new_row['invoice_fixed_data']['customer_name_id'] = customer_entity.customer_name_id
                            new_row['invoice_fixed_data']['customer_address_id'] = customer_entity.customer_address_id
                            new_row['invoice_fixed_data']['cat_regimenfiscal_sat_id'] = customer_entity.cat_regimenfiscal_sat_id
                            new_row['invoice_fixed_data']['regimen_fiscal_value'] = customer_entity.regimenfiscal_sat
                            new_row['invoice_fixed_data']['name'] = customer_entity.customer_name
                            new_row['invoice_fixed_data']['rfc'] = customer_entity.rfc
                            new_row['invoice_fixed_data']['short_name'] = customer_entity.clave_corta
                            new_row['invoice_fixed_data']['locality'] = customer_entity.locality
                            new_row['invoice_fixed_data']['cie_sap'] = customer_entity.cie_sap
                            new_row['invoice_fixed_data']['borough'] = customer_entity.borough
                            new_row['invoice_fixed_data']['state'] = customer_entity.state
                            new_row['invoice_fixed_data']['street'] = customer_entity.street
                            new_row['invoice_fixed_data']['neighborhood'] = customer_entity.neighborhood
                            new_row['invoice_fixed_data']['cp'] = customer_entity.zip_code
                            new_row['invoice_fixed_data']['outdoor_number'] = customer_entity.outdoor_number
                            new_row['invoice_fixed_data']['indoor_number'] = customer_entity.indoor_number
                            new_row['invoice_fixed_data']['country'] = customer_entity.country
                            new_row['invoice_fixed_data']['country_sat_key'] = customer_entity.sat_key
                            new_row['invoice_fixed_data']['usocfdi_sat'] = row.get('uso_cfdi')
                            new_row['invoice_fixed_data']['domicilio'] = ""
                            if(customer_entity.customer_id and customer_entity.customer_integration_id and customer_entity.customer_name_id and customer_entity.customer_address_id and customer_entity.cat_regimenfiscal_sat_id):
                                tipoProceso = tipoProceso
                            else:
                                tipoProceso = 3
                        else:
                            tipoProceso = 3
                    if row.get('ri') and row.get('serie') and row.get('area'):
                        filter_company = FilterInvoicesBatch(
                            short_name=row['area'],
                            cat_series=row['serie'],
                            ri=row['ri']
                        )
                        company_entity = company_repository.get_company_by_invoice_batch(filter_company)
                        if (company_entity):
                            row['company_id'] = company_entity.get("company_id")
                            row['cat_serie_id'] = company_entity.get("cat_serie_id")
                            row['business_area_id'] = company_entity.get("business_area_id")
                            new_row['company_id'] = company_entity.get("company_id")
                            new_row['cat_serie_id'] = company_entity.get("cat_serie_id")
                            new_row['business_area_id'] = company_entity.get("business_area_id")
                            new_row['zip_code_company'] = company_entity.get("zip_code")
                            new_row['regimen_fiscal_emisor_value'] = company_entity.get("regimen_fiscal")
                            if(company_entity.get("company_id") and company_entity.get("cat_serie_id") and company_entity.get("business_area_id")):
                                tipoProceso = tipoProceso
                            else:
                                tipoProceso = 3
                        else:
                            tipoProceso = 3
                    subtotal = 0
                    descuento_total = 0
                    for detail in row.get('batchinvoicedetaildata', []):
                        if detail:
                            new_detail = {}
                            new_detail["invoice_detail_id"] = uuid7()
                            new_detail["decimals"] = '4'
                            new_detail["quantity"] = detail.get('cantidad')
                            new_detail["clave_unidad_value"] = detail.get('medida')
                            new_detail["discount"] = detail.get('descuento')
                            new_detail["producto_servicio_value"] = detail.get('producto')
                            new_detail["unit_price"] = detail.get('precio_unitario')
                            new_detail["description"] = detail.get('concepto')
                            new_detail["objeto_impuesto"] = objeto_impuesto
                            if detail.get('medida'):
                                claveUnidad_entity = cat_repository.get_clave_unidad_data_by_clave_unidad(detail['medida'])
                                if (claveUnidad_entity):
                                    detail['cat_claveunidad_sat_id'] = claveUnidad_entity.cat_claveunidad_sat_id
                                    new_detail['cat_claveunidad_sat_id'] = claveUnidad_entity.cat_claveunidad_sat_id
                                else:
                                    tipoProceso = 3
                            else:
                                tipoProceso = 3
                            if detail.get('producto'):
                                producto_entity = cat_repository.get_productoServicio_data_by_productoServicio(detail['producto'])
                                if (producto_entity):
                                    detail['cat_producto_servicio_id'] = producto_entity.cat_producto_servicio_id
                                    new_detail['cat_producto_servicio_id'] = producto_entity.cat_producto_servicio_id
                                else:
                                    tipoProceso = 3
                            else:
                                tipoProceso = 3
                            cantidad = int(detail.get('cantidad', 0))
                            precio_unitario = float(detail.get('precio_unitario', 0.0))
                            descuento = float(detail.get('descuento', 0.0))

                            subtotal += (cantidad * precio_unitario) - descuento
                            descuento_total += descuento
                            new_detail["unidad_medida_m_u"] = ""
                            new_detail["iva_amount_withheld"] = "0"
                            new_detail["ieps_amount"] = "0"
                            new_detail.setdefault('invoice_cuenta_terceros', {})
                            new_row['invoice_details'].append(new_detail)
                            invoices_batch_detail = InvoicesBatchDetail(**detail )
                            # session_manager.session.merge(invoices_batch_detail)
                    new_row["subTotal"] = subtotal
                    tasa_iva = float(row.get('tasa_iva', 0.0))
                    ivaAmount = subtotal * tasa_iva
                    new_row["total"] = subtotal + ivaAmount
                    new_row["discount"] = descuento_total
                    row["tipo_proceso"] = 2 if tipoProceso == 1 else 3
                    fields_to_remove = [
                        "rfc", "forma_pago", "area", "tipo_ingreso", "tipo_facturacion", "uso_cfdi",
                        "subtipo_facturacion", "clase_operacion", "cp", "metodo_pago", "id_cte",
                        "invoice_batch_id", "object_status_id", "created_at", "date_batch", "created_by"
                    ]
                    for field in fields_to_remove:
                        new_row.pop(field, None)
                    if (row["tipo_proceso"] == 2):
                        json_invoices['invoice'].append(new_row)
                        invoices_batch_data = InvoicesBatch(**row )
                        # session_manager.session.merge(invoices_batch_data)
            json_result = normalize_keys_json(json_invoices)
            print(json.dumps(json_result, indent=4, default=str))
            # session_manager.session.commit()
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.UNEXPECTED_ERROR.value)

    response = invoice_created(json_result, context)
    
    return response

def normalize_keys_json(data):

    special_keys = {
        "tipo_cambio": "exchange_rate",
        "observaciones": "observations",
        "moneda": "moneda_value",
        "tasa_iva": "tax_number",
        "cc": "cost_center",
        "cantidad": "quantity",
        "serie": "serie_value",
        "solicita_factura": "requesting_user",
        "medida": "unit_price",
        "precio_unitario": "clave_unidad_value",
        "producto": "producto_servicio_value",
        "concepto": "description",
        "descuento": "discount",
    }

    def normalize(item):
        """Normaliza un solo objeto o lista de objetos."""
        if isinstance(item, dict):
            # Normaliza claves y valores de un diccionario
            return {
                special_keys.get(k, k): normalize(v) for k, v in item.items()
            }
        elif isinstance(item, list):
            # Normaliza cada elemento de una lista
            return [normalize(i) for i in item]
        else:
            # Deja valores escalares sin cambios
            return item
        
    return normalize(data)

