import uuid
from application.actions.invoice.invoice_builder import build_invoice_json
from application.actions.invoice.invoice import process_invoice_data, invoice_created
from domain.utils.replace_to_str import to_uuid
from result import Err
from domain.utils.constants import ErrorCode, OkCode
import logging
logger = logging.getLogger(__name__)

def normalize_invoice_request_input(data: dict, context, type_process) -> dict:
    #-----------------------------PROCESO ESTACIONAMIENTOS--------------------------------
    
    logger.debug(f"dentro del normalize billing-collect.invoice-request.create.in") 

    if type_process == "02":
        #aqui se manda a formar el jspon usando el Builder
        json_result_des = build_invoice_json(data)
        if not json_result_des:
            return Err(f"No se pudo construir el JSON de la factura: {json_result_des}")
        
        #Se desestructura para que pueda ser leido por el invoice.py
        for entry in json_result_des.get("data", []):
            json_result = entry
            logger.debug(f"dentro del get json_result_des  billing-collect.invoice-request.create.in") 
            logger.debug(json_result) 

        #Se manda a timbrar y guardar al invoice.py    
        try:      
            logger.debug(f"antes de invocar  invoice_created billing-collect.invoice-request.create.in") 
            response = invoice_created(json_result, context)
            logger.debug(f"despues de invocar  invoice_created billing-collect.invoice-request.create.in  {str(response)} ") 
        except Exception as e:
            return Err(f"Error al crear la factura: {response}")   
    
        if isinstance( response, Err):
            return Err(f"No se pudo procesar la solicitud de factura: {response}")
        else:
            message = response.unwrap()
            if isinstance(message, list):
                message = message[0]

            if isinstance(message, str):
                if ":" in message:
                    folio = message.split(":")[1].strip()
                else:
                    folio = message.strip()
            else:
                return Err(f"Formato inesperado en la respuesta: {message}")
            return {
                "data": json_result_des.get("data", []),
                "folio": folio
            }

    #--------------------------------PROCESO BATCH------------------------------------------
    if type_process == "01" and "invoice" in data:
        normalized = {
            "data": []
        }

        #Se extraen y reagrupan todos los datos para que lo pueda interpretar el Builder
        for entry in data["invoice"]:
            general_public = entry.get('general_public', {})
            contracts = entry.get("contracts", [])
            relation_cfdi = entry.get("related_cfdis", [])

            customer_data = get_customer(entry.get("customer", []))
            invoice_details = get_invoice_details(entry.get("invoice_details", []), entry)
            invoice_classification = get_classification(entry.get("invoice_classification", []))
        
            invoice = {
                "observations": entry.get("observations", ""),
                "cost_center": entry.get("cost_center", ""),
                "ri": entry.get("ri", ""),
                "exchange_rate": entry.get("exchange_rate", "1"),
                "requesting_user": entry.get("requesting_user", ""),
                "subsidiary_id": entry.get("subsidiary_id", ""),
                "date_request": str(entry.get("date_batch","")),
                "invoice_id": entry.get("invoice_id", ""),
                "show_address_pdf": entry.get("show_address_pdf", False),
                "manual_send": entry.get("manual_send", False),
                "serie_value": entry.get("serie_value", ""),
                "iva_cat_taxes_id": entry.get("iva_cat_taxes_id", ""),
                "IVA": entry.get("IVA", "0.0"),
                "tax_value": entry.get("tax_value", "0.0"),
                "tax_number": entry.get("tax_number", "0.0"),
                "cat_metodopago_sat_id": entry.get("cat_metodopago_sat_id", ""),
                "metodo_pago_value": entry.get("metodo_pago_value", ""),
                "cat_moneda_sat_id": entry.get("cat_moneda_sat_id", ""),
                "moneda_value": entry.get("moneda_value", ""),
                "company_id": entry.get("company_id", ""),
                "cat_serie_id": entry.get("cat_serie_id", ""),
                "business_area_id": entry.get("business_area_id", ""),
                "zip_code_company": entry.get("zip_code_company", ""),
                "regimen_fiscal_emisor_value": entry.get("regimen_fiscal_emisor_value", ""),
                "sender_address_id": entry.get("sender_address_id", ""),
                "cat_formapago_sat_id": entry.get("cat_formapago_sat_id", ""),
                "forma_pago_value": entry.get("forma_pago_value", ""),
                "subtotal": entry.get("subTotal", "0.0"),
                "total": entry.get("total", "0.0"),
                "discount": entry.get("discount", "0.0"),
                "customer": customer_data,
                "invoicedetail": invoice_details,
                "clasification": invoice_classification,
            }
    
            if general_public:
                general_public_data = get_general_public(general_public)
                if general_public_data:
                    invoice["general_public"] = general_public_data
            else: 
                invoice["general_public"] = general_public

            if contracts:
                contracts_data = get_contracts(contracts)
                if contracts_data:
                    invoice["contracts"] = contracts_data
            else:
                invoice["contracts"] = contracts

            if relation_cfdi: 
                relation_data = get_related_cfdis(relation_cfdi)
                if relation_data:
                    invoice["related_cfdis"] = relation_data
            else:
                invoice["related_cfdis"] = relation_cfdi

            normalized["data"].append({        
                "invoice": [invoice]
            })
        #Se manda a crear el Json al Builder
        json_result_des = build_invoice_json(normalized)
        if not json_result_des:
            raise ValueError("No se pudo construir el JSON de la factura. Verifique los datos de entrada.")
        
        #Se desestructura para que pueda ser leido por el invoice.py
        for entry in json_result_des.get("data", []):
            json_result = entry
            logger.debug(f"dentro del get json_result_des  billing-collect_batch-builder") 
            logger.debug(json_result) 
        #Se manda a timbrar y guardar al invoice.py    
        try:      
            response = process_invoice_data(json_result, context)
        except Exception as e:
            return Err(ErrorCode.UNEXPECTED_ERROR.value)
        
        if not response:
            raise ValueError("No se pudo procesar la solicitud de factura. Verifique los datos de entrada.")
        
        #Retorna el response para extraer los folios
        return response
    raise ValueError("Formato de entrada no reconocido")

#-----------------------------------------Funciones para formar la Data-------------------------------------------
def get_customer (customer):
    result = []
    if isinstance(customer, list):
        for cust in customer:
            result.append({
                "customer": cust.get("customer", ""),
                "invoice_id": cust.get("invoice_id", ""),
                "cat_usocfdi_sat_id": cust.get("cat_usocfdi_sat_id", ""),
                "customer_id": cust.get("customer_id", ""),
                "customer_name_id": cust.get("customer_name_id", ""),
                "customer_address_id": cust.get("customer_address_id", ""),
                "cat_regimenfiscal_sat_id": cust.get("cat_regimenfiscal_sat_id", ""),
                "regimenfiscal_sat" : cust.get("regimenfiscal_sat", ""),    
                "regimen_fiscal_value": cust.get("regimen_fiscal_value", ""),
                "name": cust.get("name", ""),
                "rfc": cust.get("rfc", ""),
                "short_name": cust.get("short_name", ""),
                "locality": cust.get("locality", ""),
                "cie_sap": cust.get("cie_sap", ""),
                "borough": cust.get("borough", ""),
                "state": cust.get("state", ""),
                "street": cust.get("street", ""),
                "neighborhood": cust.get("neighborhood", ""),
                "usocfdi_sat": cust.get("usocfdi_sat", ""),
                "cp": cust.get("cp", ""),
                "outdoor_number": cust.get("outdoor_number", ""),
                "indoor_number": cust.get("indoor_number", ""),
                "country": cust.get("country", ""),
                "country_sat_key": cust.get("country_sat_key", ""),
                "domicilio": cust.get("domicilio", "")
            })
    else:
        result.append(customer)
    return result

def get_invoice_details(invoice_details, entry):
    result = []
    if isinstance(invoice_details, list):
        for detail in invoice_details:
            result.append({
                "quantity": detail.get("quantity", ""),
                "unit_price": detail.get("unit_price", ""),
                "discount": detail.get("discount", ""),
                "producto": detail.get("producto_servicio_value", ""),
                "cat_producto_servicio_id": detail.get("cat_producto_servicio_id"),
                "medida": detail.get("clave_unidad_value", ""),
                "concept": detail.get("description", ""),
                "cost_center": entry.get("cost_center", ""),
                "ieps_tax_number": detail.get("ieps_tax_number", ""),
                "claveunidad_sat": detail.get("cat_claveunidad_sat", ""),
                "description": detail.get("description", ""),
                "cat_claveunidad_sat_id": detail.get("cat_claveunidad_sat_id", ""),
                "subtotal": detail.get("subtotal", ""),
                "iva_amount": detail.get("iva_amount", ""),
                "total": detail.get("total", ""),
                "cuenta_predial_numero": "",
                "unidad_medida_m_u": detail.get("unidad_medida_m_u", ""),
                "decimals": detail.get("decimals", 0),
                "invoice_detail_id": detail.get("invoice_detail_id", ""),
                "clave_unidad_value": detail.get("clave_unidad_value", ""), 
                "producto_servicio_value": detail.get("producto_servicio_value", ""),
                "objeto_impuesto": detail.get("objeto_impuesto", "")
            })
    else:
        result.append(invoice_details)
    return result

def get_classification(invoice_classification):
    result = []
    if isinstance(invoice_classification, list):
        for classification in invoice_classification:
            result.append({
                "invoice_classification_id": classification.get("invoice_classification_id", ""),
                "cat_invoice_type_id": classification.get("cat_invoice_type_id", ""),
                "cat_invoice_subcategory_id": classification.get("cat_invoice_subcategory_id", ""),
                "cat_invoice_operation_class_id": classification.get("cat_invoice_operation_class_id", ""),
                "cat_payment_invoice_id": classification.get("cat_payment_invoice_id", "")
            })
    else:
        result.append(invoice_classification)
    return result

def get_general_public(general_public):
    result = []
    general_data = {
        "perioricidad_value": general_public.get("perioricidad_value", ""),
        "meses_value": general_public.get("meses_value", ""),
        "year": general_public.get("year", ""),
        "cat_periodicidad_sat_id": to_uuid(general_public.get("cat_periodicidad_sat_id", "")),
        "cat_meses_sat_id": to_uuid(general_public.get("cat_meses_sat_id", "")),
        "general_public_id": to_uuid(general_public.get("general_public_id", "")),
        "document_id": to_uuid(general_public.get("document_id", "")),
        "cat_document_type_id": to_uuid(general_public.get("cat_document_type_id", ""))
    }
    result.append(general_data)
    return result[0]

def get_cuentas_terceros(cuentas_terceros):
    result = []
    if isinstance (cuentas_terceros, list):
        for cuenta_data in cuentas_terceros:
            result.append({
                "rfc": cuenta_data.get("rfc", ""),
                "name": cuenta_data.get("name", ""),
                "cp": cuenta_data.get("cp", ""),
                "cat_regimenfiscal_sat_id": to_uuid(cuenta_data.get("cat_regimenfiscal_sat_id", ""))
            })
    else:
        result.append(cuentas_terceros)
    return result

def get_related_cfdis(related_cfdis):
    result = []
    if isinstance(related_cfdis, list):
        for relation in related_cfdis:
            result.append({
                "cfdi_relationship_id": to_uuid(relation.get("cfdi_relationship_id", "")),
                "document_id": to_uuid(relation.get("document_id", "")),
                "related_document_id": to_uuid(relation.get("related_document_id", "")),
                "cat_document_type_id": to_uuid(relation.get("cat_document_type_id", "")),
                "date": relation.get("date", ""),
                "cat_tiporelacion_sat_id": to_uuid(relation.get("cat_tiporelacion_sat_id", "")),
                "object_status_id": to_uuid(relation.get("object_status_id", "")),
                "is_cancellation": relation.get("is_cancellation", False),
            })
    else:
        result.append(related_cfdis)
    return result

def get_contracts(contracts):
    result = []
    if isinstance (contracts, list):
        for contract in contracts:
            result.append({
                "contract_invoice_id": to_uuid(contract.get("contract_invoice_id", "")),
                "invoice_id": to_uuid(contract.get("invoice_id", "")),
                "contract_id":to_uuid(contract.get("contract_id", "")),
                "amount_to_bill": contract.get("amount_to_bill", ""),
                "percentage": contract.get("percentage", "0.0"),
                "total_amount": contract.get("total_amount", "0.0"),
                "object_status_id": to_uuid(contract.get("object_status_id", ""))
            })
    else:
        result.append(contracts)
    return result
#------------------------------------------------------------------------------------------------------------
