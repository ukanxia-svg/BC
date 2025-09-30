from application.actions.custom_action import register_action
from domain.utils.replace_to_str import to_uuid, transform_result, check_required_fields, validar_rfc_y_regimen
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.invoice_request_utils import is_positive_numeric, is_alpha_string, is_numeric_string, has_no_whitespace, is_valid_postal_code
from infrastructure.session_manager import SessionManager
from uuid_extensions import uuid7
import pendulum
from decimal import Decimal, ROUND_HALF_UP
from domain.repositories.electronic_postmark.electronic_postmark import (
    ElectronicPostmarkRepository,
)
from domain.utils.constants import SCHEMA_BILLING_MONGO
from application.events_manager import DOMAIN_EVENTS
from infrastructure.no_sql_session import NoSQLSessionManager
from domain.utils.status_enums import Generico, StatusContracts, StatusCustomerNames, Taxes, StatusClient, StatusInvoiceRequest
from domain.utils.constants import CatDocumentTypes, ErrorCode, Subsidiaries, TZ, Features, FormatService
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.catalogs.catalogs_repository import CatalogsRepository
from domain.repositories.invoice.invoice_request_repository import InvoiceRequestRepository
from domain.repositories.Contract.contract import ContractRepository
from domain.repositories.mongo.mongo_manager import MongoManger
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.repositories.base_repository import BaseRepository
from domain.repositories.companies.company import CompanyRepository
from domain.entities.filter import FilterContract, FilterInvoicesBatch, FilterInvoiceSolicitude
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.repositories.electronic_postmark.electronic_postmark import ElectronicPostmarkRepository
from domain.utils.batch_billing.build_invoice.normalize_builder_invoice import normalize_invoice_request_input
from domain.utils.flags import handle_variables
from result import Err, Ok 
import logging
logger = logging.getLogger(__name__)

@register_action("billing-collect.invoice-request.create.in")
def invoice_request_create(data, context, tools):
    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager=session_manager)
        invoice_repo = InvoiceRequestRepository(session=session_manager.session)
        repository = BaseRepository(model=None, session=session_manager.session)
        company_repository = CompanyRepository(model=None, session=session_manager)
        
        for request in data.get("invoice_request", []):
            for invoice in request.get("invoice", []):
                customer_info = invoice.get("customer", [{}])[0]
                detail_info = invoice.get("invoicedetail", [])

                validate = validate_request_input_data(request, invoice, customer_info, detail_info, invoice_repo, context)
                if validate is not True:
                    return validate

                rfc = customer_info.get("rfc", "").upper()
                zip_code = customer_info.get("zip", "").upper()
                customer_name = customer_info.get("customer_name", "").upper()
                street = customer_info.get("street", "").upper()
                outdoor_number = customer_info.get("outdoor_number", "").upper()
                indoor_number = customer_info.get("indoor_number", "").upper()
                neighborhood = customer_info.get("neigborhood", "").upper()
                regimen_fiscal = customer_info.get("regimen_fiscal", "").upper()
                process_type = request.get("process_type", "")
                variables_customer = handle_variables(Features.FEATURE_VARIABLE_CUSTOMER.value)
                filter_company = FilterInvoicesBatch(
                    short_name=invoice.get("business_area"), 
                    cat_series=invoice.get("serie") ,
                    ri=invoice.get("ri")
                )
                company_data = company_repository.get_company_by_invoice_batch(filter_company)
                company_name = company_data["company_name"]
                #Comprueba que exsista el cliente conforme a los criterios y trae todos sus datos
                if rfc == "XAXX010101000":
                    customer = variables_customer["general_public"]["customer"].get("short_name")
                    existing_customer = customer_repo.get_customers_complete_data_by_filters(
                        short_name = str(customer)
                    )
                else:
                    existing_customer = customer_repo.get_customers_complete_data_by_filters(
                        rfc, 
                        zip_code, 
                        customer_name
                    )
                invoice_data_id = None
                if not existing_customer:
                    if process_type == FormatService.EXCHANGE.value:
                        return Err(f"No es posible crear cliente nuevo para este servicio")
                    #Si no existe el cliente, manda a crear un nuevo cliente
                    format_rfc = invoice_repo.get_tax_identification(rfc)
                    if format_rfc is not True:
                        return Err(f"El RFC {rfc} no cumple con el formato requerido")
                    validate_tax_regime = validar_rfc_y_regimen(rfc, regimen_fiscal)
                    if validate_tax_regime is not True:
                        return validate_tax_regime
                    client_new = data_client_new(
                        context, 
                        rfc,
                        zip_code,
                        customer_name,
                        street,
                        outdoor_number,
                        indoor_number,
                        neighborhood,
                        regimen_fiscal,
                        repository,
                        invoice_repo,
                        request,
                        variables_customer
                    )
                    customer_data = client_new[0]
                    logger.info(f"Se va a crear este cliente nuevo: {customer_data}")
                    customer_build = build_data_customer(customer_data, customer_info)
                    invoice_data_id = invoice_repo.save_invoice_request_to_db(request, invoice, customer_build, session_manager, context, company_name)     
                    result_data = deep_type_to_string(client_new[0])
                    # Asegurar que los generadores se conviertan en listas
                    if hasattr(result_data, '__iter__') and not isinstance(result_data, (str, dict)):
                        result_data = list(result_data) if not isinstance(result_data, list) else result_data

                    new_request_id = str(uuid7())
                    tools["message_handler"].set_domain_events_in_kafka(
                        new_request_id,
                        None, 
                        domain_event={
                            "event": "negotiation.customers.create.in",
                            "data": result_data
                        },
                        context= {
                            "event": "negotiation.customers.create.in",
                            "request_id": new_request_id
                        }
                    )
                    return Ok("Registrando Cliente")
                else:
                    #guarda los datos del cliente existente
                    invoice_data_id = invoice_repo.save_invoice_request_to_db(request, invoice, existing_customer, session_manager, context, company_name)

                    if request.get("process_type" ,"") == FormatService.EXCHANGE.value:
                        return Ok("Solicitud pendiente de aprobacion")
                    
                    invoice_complete = invoice_repo.get_full_invoice_request_data(invoice_data_id)
                    if not invoice_complete:
                        return Err("No se encontraron datos de factura")
                    
                    result = process_invoice_request(
                        invoice_data_id,
                        zip_code,
                        context,
                        invoice_complete
                    )
                    if isinstance(result, Err):
                        return Err(f"Error {result.value}")
        return result

def invoice_request_update(data, context):
    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager=session_manager)
        invoice_repo = InvoiceRequestRepository(session=session_manager.session)

        logger.info(f"data recibida de customer_action: {data}, context: {context}")
        customer_data = invoice_repo.verify_customer_id(str(data))
        logger.info(f"customer_data: {customer_data}")
        invoice_data_id = customer_data.invoice_request_id
            
        existing_customer = customer_repo.get_customers_complete_data_by_filters(
            customer_id=str(customer_data.customer_id)
        )
        zip_code = existing_customer.get("zip_code") or customer_data.zip or None

        logger.info(f"existing_customer: {existing_customer}")
        if not existing_customer:
            logger.info(f"[FLUJO] Cliente no encontrado, retornando ValueError")
            return ValueError(f"Cliente aun no registrado o no registrado correctamente")
        
        invoice_repo.update_invoice_request_with_customer(invoice_data_id, existing_customer)
        invoice_complete = invoice_repo.get_full_invoice_request_data(invoice_data_id)
        if not invoice_complete:
           return Err("No se encontraron datos de factura")
        try:
            logger.info(f"[FLUJO] Procesando solicitud de factura con ID {invoice_data_id}")
            result = process_invoice_request(
                invoice_data_id,
                zip_code,
                context,
                invoice_complete,
            )
            if isinstance(result, Err):
                return Err(f"Error al procesar la solicitud de factura: {result.value}")
        except Exception as e:
            logger.error(f"[FLUJO] Error al procesar la solicitud de factura: {str(e)}")
            return Err(f"{str(e)}")
    return result

@register_action("billing-collect.invoice-request-decline.create.in")
def invoice_request_decline(data, context):
    with SessionManager() as session_manager:
        invoice_repo = InvoiceRequestRepository(session=session_manager.session)

        invoice_request_id = data.get("invoice_request_id")
        invoice_request = invoice_repo.get_invoice_request(invoice_request_id)
        if not invoice_request:
            return Err(f"No se encontro la Solicitud relacionada con: {invoice_request_id}")
        folio_request =str(invoice_request["invoice_request"]["folio_request"])  
        invoice_complete = invoice_repo.get_full_invoice_request_data(invoice_request_id)
        if not invoice_complete:
            return Err("No se encontraron datos de Solicitud")
        
        if data.get("action_state") == "DECLINE":
            invoice_repo.update_invoice_request_status(
                invoice_request_id,
                object_status_id=StatusInvoiceRequest.RECHAZADO.value
            )
            folio_request =str(invoice_request["invoice_request"]["folio_request"])
        else:
            return Err("No se pudo realizar bien la operacion")
    return Ok({"folio_request": folio_request})

@register_action("billing-collect.invoice-request-exchange.create.in")
def application_process(data, context):
    with SessionManager() as session_manager:
        invoice_repo = InvoiceRequestRepository(session=session_manager.session)

        invoice_request_id = data.get("invoice_request_id")
        invoice_request = invoice_repo.get_invoice_request(invoice_request_id)
        if not invoice_request:
            return Err(f"No se encontro la Solicitud relacionada con: {invoice_request_id}")
        folio_request =str(invoice_request["invoice_request"]["folio_request"])  
        zip_code = invoice_request["invoice_customer"]["zip"]
        invoice_complete = invoice_repo.get_full_invoice_request_data(invoice_request_id)
        if not invoice_complete:
            return Err("No se encontraron datos de Solicitud")
        
        if data.get("action_state") == "DECLINE":
            invoice_repo.update_invoice_request_status(
                invoice_request_id,
                object_status_id=StatusInvoiceRequest.RECHAZADO.value
            )
            folio_request =str(invoice_request["invoice_request"]["folio_request"])
            return Ok(folio_request)
        try:
            logger.info(f"[FLUJO] Procesando solicitud de factura con ID {invoice_request_id}")
            result = process_invoice_request(
                invoice_request_id,
                zip_code,
                context,
                invoice_complete,
            )
            if isinstance(result, Err):
                return Ok({"error": folio_request})
            else:
                invoice_repo.update_invoice_request_status(
                    invoice_request_id, 
                    object_status_id=StatusInvoiceRequest.PROCESADA.value
                ) 
                data = result.unwrap()
                traking_folio = str(data.get("folio"))
                
        except Exception as e:
            logger.error(f"[FLUJO] Error al procesar la solicitud de factura: {str(e)}")
            return Ok({"error": folio_request})
    return Ok({
            "folio_request": folio_request,
            "tracking_folio": traking_folio
        })
    
def process_invoice_request(invoice_data_id, zip_code, context, invoice_complete):
    try:
        logger.info(f"[FLUJO] Obteniendo datos completos de invoice ID {invoice_data_id}")
        regrouped_data = build_regrouped_data_from_db(
            invoice_complete.get("invoice", []),
            invoice_complete.get("customer", []),
            invoice_complete.get("details", []),
            invoice_complete.get("related_cfdis", []),
            zip_code,
        )
        if isinstance(regrouped_data, Err):
            return Err(f"Error en agrupamiento: {regrouped_data.value}")
        enriched_invoice = normalize_invoice_request_input(regrouped_data, context, type_process="02")
        if isinstance(enriched_invoice, Err):
            return Err(f"Error en normalización: {enriched_invoice.value}")
        with NoSQLSessionManager(SCHEMA_BILLING_MONGO) as session:
            mongo_repo = MongoManger(session)
            mongo_repo.save_json_into_mongo(data_type="json", data=enriched_invoice["data"])
    except Exception as e:
        logger.error(f"[FLUJO] Error al procesar la solicitud de factura: {str(e)}")
        return Err(f"{str(e)}")
    return Ok(enriched_invoice)

#Funcion que se encarga de reagrupar los datos de la BD para que lo pueda interpretar la build
def build_regrouped_data_from_db(
        invoice, 
        customer, 
        details, 
        related_cfdis,
        zip_code
    ):
    with SessionManager() as session_manager:
        invoice_repo = InvoiceRequestRepository(session=session_manager.session)
        postmark_repository = ElectronicPostmarkRepository(session_manager=session_manager)
        contract_repository = ContractRepository(session_manager=session_manager)
        cat_repository = CatalogsRepository(session_manager=session_manager)
        repository = BaseRepository(model=None, session=session_manager.session)
        company_repository = CompanyRepository(model=None, session=session_manager)
        cat_tax_repository = CatTaxesRepository(model=None, session=session_manager)

        logger.info(f"[FLUJO] build_regrouped_data_from_db iniciado")
        if not zip_code:
            return Err(f"Error: No se pudo obtener el código postal del cliente")
        
        address_data = invoice_repo.get_address_from_zip(zip_code)
        if not address_data:
            return Err(f"Error al obtener los datos de la dirección del cliente con ZIP: {zip_code}") 
        
        payment_invoice_data = repository.find_data_by_name(CatPaymentInvoice, invoice.payment_invoice)
        if not payment_invoice_data:
            return Err(f"Error en tipo de ingreso: {invoice.payment_invoice} no encontrada en el catálogo")
        
        filter_company = FilterInvoicesBatch(short_name=invoice.business_area, cat_series=invoice.serie ,ri=invoice.ri)
        company_data = company_repository.get_company_by_invoice_batch(filter_company)
        logger.info(f"company_data: {company_data}")
        if not company_data:
            return Err(f"Error en compañia business_area, serie o ri: no son validos {company_data}")
  
        moneda_data = repository.find_by_short_name(CatMonedaSat, invoice.currency)
        if not moneda_data:
            return Err(f"Error en tipo de ingreso: {invoice.currency} no es un dato valido")
        
        existing_customer = {
            "customer_id": to_uuid(customer.customer_id),
            "customer_name_id": to_uuid(customer.customer_name_id),
            "customer_address_id": to_uuid(customer.customer_address_id),
            "invoice_id":invoice.invoice_id,
            "reference_key": customer.reference_key or "",
            "name": customer.customer_name or "",
            "short_name": customer.short_name or "",
            "customer_name": customer.customer_name or "",
            "rfc": customer.rfc,
            "cie_sap": customer.cie_sap or "",
            "street": customer.street or "",
            "outdoor_number": customer.outdoor_number if customer.outdoor_number else "S/N",
            "indoor_number": customer.indoor_number if customer.indoor_number else "",
            "neighborhood": address_data["neighborhood"]["short_name"] if address_data else customer.neighborhood or "",
            "borough": address_data["municipality"]["short_name"] if address_data else customer.municipality,
            "locality": address_data["city"]["short_name"] if address_data else customer.city,
            "state": address_data["state"]["short_name"] if address_data else customer.state,
            "zip_code": address_data["zip_code"]["code"] if address_data else customer.zip,
            "country": address_data["country"]["short_name"] if address_data else customer.country,
            "country_sat_key": customer.country_sat_key or "",
            "city": address_data["city"]["short_name"] if address_data else customer.city,
            "municipality": address_data["municipality"]["short_name"] if address_data else customer.municipality,
            "regimen_fiscal": customer.regimenfiscal_sat,
            "regimenfiscal_sat": customer.regimenfiscal_sat,
            "cat_regimenfiscal_sat_id": to_uuid(customer.cat_regimenfiscal_sat_id) if customer.cat_regimenfiscal_sat_id else None,
            "account_sap": customer.account_sap or "",
            "associated_account": customer.associated_account or "",
            "object_status_id": to_uuid(customer.object_status_id),
            "subsidiary_id": to_uuid(customer.subsidiary_id)
        }

        invoice_detail = []

        for detail in details:              
            filter_tax = FilterInvoicesBatch(subsidiary_id=str(customer.subsidiary_id),cat_type_tax_id=Taxes.IEPS.value,tax_number=detail.ieps_tax_number)
            ieps_result = cat_tax_repository.get_tax_by_subsidiary(filter_tax)
            ieps_data = transform_result(ieps_result)
            filter_tax = FilterInvoicesBatch(subsidiary_id=str(customer.subsidiary_id),cat_type_tax_id=Taxes.IEPS.value,tax_number="0")
            withheld_result = cat_tax_repository.get_tax_by_subsidiary(filter_tax)
            withheld_data = transform_result(withheld_result)

            unit_price = Decimal(detail.unit_price or '0')
            discount = Decimal(detail.discount or '0')

            invoice_detail_data = {
                    "quantity": str(detail.quantity),
                    "unit_price": str(unit_price) if detail.unit_price else "0",
                    "discount": str(discount) if detail.discount else "0",
                    "producto": detail.producto,
                    "medida":detail.medida,
                    "concept": detail.concept,
                    "cost_center": detail.cost_center if detail.cost_center else "",
                    "ieps_amount": detail.ieps_tax_number if detail.ieps_tax_number else "0",
                    "ieps_cat_taxes_id": ieps_data["cat_tax_id"] if ieps_data else None,
                    "iva_amount_withheld": "0",
                    "withheld_iva_cat_taxes_id": withheld_data["cat_tax_id"] if withheld_data else None,
                    "cuenta_predial_numero": detail.cuenta_predial_numero if detail.cuenta_predial_numero else "",
                }

            if detail.ct_rfc and detail.ct_name and detail.ct_regimenfiscal and detail.ct_cp:
                regimenfiscal_id = repository.get_data_by_regimenfiscal(CatRegimenfiscalSat, details.ct_regimenfiscal)
                if not regimenfiscal_id:
                    return Err(f"Error ct_regimenfiscal: {details.ct_regimenfiscal} no es valido")
                data_cuenta_terceros = {
                    "invoice_cuenta_terceros_id": uuid7(),
                    "rfc": detail.ct_rfc,
                    "name": detail.ct_name,
                    "cp": detail.ct_cp,
                    "cat_regimenfiscal_sat_id": regimenfiscal_id.cat_regimenfiscal_sat_id,
                }
                invoice_detail_data["invoice_cuenta_terceros"] = data_cuenta_terceros
            else:
                invoice_detail_data["invoice_cuenta_terceros"] = None
            if not invoice_detail_data:
                return Err(f"Detalle de factura incompleto")
            invoice_detail.append(invoice_detail_data)
    
        invoice_data = {
            "subsidiary_id": to_uuid(invoice.subsidiary),
            "date_request": invoice.date_request.isoformat(),
            "invoice_id": str(invoice.invoice_id),
            "process_type": invoice.process_type or "00",
            "customer": [existing_customer],
            "iva_tax_number": invoice.iva_tax_number,
            "cost_center": invoice.cost_center,
            "currency": str(moneda_data.c_moneda) if moneda_data else "",
            "formapago": invoice.formapago,
            "ri": invoice.ri,
            "contract": invoice.contract,
            "exchange_rate": invoice.exchange_rate,
            "payment_invoice": payment_invoice_data.name if payment_invoice_data else "",
            "invoice_type": invoice.invoice_type,
            "invoice_subcat": invoice.invoice_subcat,
            "operation_class": invoice.operation_class,
            "requesting_user": invoice.requesting_user,
            "usocfdi": invoice.usocfdi,
            "metodopago": invoice.metodopago,
            "regimen_fiscal_emisor_value": str(company_data["regimen_fiscal"]) if company_data.get("regimen_fiscal") else "",
            "subtotal": str(invoice.subtotal),
            "total": str(invoice.total),
            "discount": str(invoice.discount),
            "gp_year": invoice.gp_year,
            "gp_periodicidad_sat": invoice.gp_periodicidad_sat,
            "gp_meses_sat": invoice.gp_meses_sat,
            "business_area": invoice.business_area,
            "business_area_id": str(company_data["business_area_id"]),
            "sender_address_id": str(company_data["sender_address_id"]) if company_data.get("sender_address_id") else "",
            "serie_value": str(company_data["series_short_name"]) if company_data.get("series_short_name") else "",
            "zip_code_company": str(company_data["zip_code"]) if company_data.get("zip_code") else "",
            "company_id": str(company_data["company_id"]) if company_data.get("company_id") else "",
            "cat_serie_id": str(company_data["cat_serie_id"]) if company_data.get("cat_serie_id") else "",
            "serie": str(invoice.serie),
            "serial_number": str(invoice.serial_number),
            "invoicedetail": invoice_detail,
            "format_stamp": True,
            "request_input_id": str(invoice.request_id) if invoice.request_id else None,
        }
        if customer.rfc == 'XAXX010101000':
            periodicidad_data = cat_repository.get_cat_periodicidad_data_by_periodicidad_sat(invoice.gp_periodicidad_sat)
            if not periodicidad_data:
                return Err(f"Error gp_periodicidad_sat: {invoice.gp_periodicidad_sat} no es valido")
            meses_data = cat_repository.get_cat_meses_data_by_meses_sat(invoice.gp_meses_sat)
            if not meses_data:
                return Err(f"Error gp_meses_sat: {invoice.gp_meses_sat} no es valido")
            general_public = {
                "perioricidad_value": invoice.gp_periodicidad_sat,
                "meses_value": invoice.gp_meses_sat,
                "general_public_id": uuid7(),
                "document_id": invoice.invoice_id,
                "cat_meses_sat_id": meses_data.cat_meses_sat_id,
                "cat_periodicidad_sat_id": periodicidad_data.cat_periodicidad_sat_id,
                "year": invoice.gp_year,
                "cat_document_type_id": CatDocumentTypes.FACTURA.value
            }
            invoice_data["general_public"] = general_public
            if not general_public:
                return Err(f"Error faltan datos de publico en general o datos invalidos")
        else:
            invoice_data["general_public"] = None
        if related_cfdis:
            for relation in related_cfdis:
                related_data = postmark_repository.get_customer_from_electronic_postmark(relation.related_invoice, CatDocumentTypes.FACTURA.value)
                if not related_data:
                    return Err(f"Error related_invoice: {relation.related_invoice} no se encontro registro")
                elif related_data and customer.customer_id and str(related_data.customer_id) == str(customer.customer_id):
                    tiporelacion_data = cat_repository.get_tiporelacion_by_tiporelacion_sat(relation.relation_type)
                    if not tiporelacion_data:
                        return Err(f"Error relation_type: {relation.relation_type} dato invalido")
                    elif tiporelacion_data and int(related_cfdis[0].relation_type) != 1:
                        invoice_relation = []
                        invoice_relation.append({
                            "clave_tipo_relacion_sat": relation.relation_type,
                            "uuid_postmark_related":relation.related_invoice,
                            "cfdi_relationship_id": uuid7(),
                            "document_id": invoice.invoice_id,
                            "related_document_id": related_data.cfdi_id,
                            "cat_document_type_id": CatDocumentTypes.FACTURA.value,
                            "date": pendulum.now(TZ).start_of("day"),
                            "cat_tiporelacion_sat_id": tiporelacion_data.cat_tiporelacion_sat_id,
                            "object_status_id": tiporelacion_data.object_status_id,
                            "is_cancellation": int(relation.relation_type) != 7,
                        })
                        invoice_data["related_cfdis"] = invoice_relation
                    else:
                        return Err(f"{ErrorCode.INVALID_RELATION.value}")
                else:
                    return Err(f"{ErrorCode.DIFFERENT_CLIENT.value}")
        if invoice.contract:
            if invoice.cost_center:
                return Err(f"El contrato {invoice.contract} no requiere un centro de costo")
            filter_contract = FilterContract(customer_id=customer.customer_id ,short_name=invoice.contract)
            contract_id = contract_repository.get_contract_for_request(filter_contract)
            if not contract_id:
                return Err(f"Error contract: {invoice.contract} no tiene relacion con el cliente")
            else:
                contracts = []
                contracts.append({
                    "contract_id": contract_id,
                    "contract_invoice_id": uuid7(),
                    "invoice_id": invoice.invoice_id,
                    "amount_to_bill": invoice.subtotal,
                    "percentage": "100",  
                    "total_amount": invoice.total,
                    "object_status_id": StatusContracts.ACTIVO.value
                })      
            invoice_data["contracts"] = contracts
        regrouped_data = {
            "invoice_request": [
                {      
                    "invoice": [invoice_data]
                }
            ]
        }
        logger.info(f"[FLUJO] build_regrouped_data_from_db completado exitosamente")
    return regrouped_data

def data_client_new(
    context, 
    rfc,
    zip,
    customer_name,
    street,
    outdoor_number,
    indoor_number,
    neighborhood,
    regimen_fiscal,
    repository,
    invoice_repo,
    request,
    variables_customer
):
    regimenfiscal_data = repository.get_data_by_regimenfiscal(CatRegimenfiscalSat, regimen_fiscal)
    address_data = invoice_repo.get_address_from_zip(zip, neighborhood)

    varibles = None
    if request.get("process_type") == "01":
        varibles = variables_customer["parking"]
    elif request.get("process_type") == "02":
        varibles = variables_customer["exchange"]

    customer_type = varibles["cat_customer_type_id"].get("id", "")
    customer_categoty = varibles["cat_customer_category_id"].get("id", "")
    customer_classification = varibles["cat_customer_classification_id"].get("id", "")
    customer_industry = varibles["cat_industry_id"].get("id", "")
    customer_account_group = varibles["account_group_sap_id"].get("id", "")
    customer_associated_account = varibles["associated_account"].get("id", "")
    customer_inventory = varibles["cat_inventory_type_id"].get("id", "")

    subsidiary_session = request.get("subsidiary")

    customer_id = str(uuid7())
    customer_name_id = str(uuid7())
    customer_address_id = str(uuid7())

    customer = {
        "customer_id": customer_id,
        "name": customer_name,
        "short_name": "",
        "long_name": customer_name,
        "rfc": rfc,
        "zip_code": zip,
        "cat_customer_type_id": customer_type,
        "cat_region_id": str(address_data["country"]["cat_region_id"]),
        "cat_country_id": str(address_data["country"]["id"]),
        "cat_state_id": str(address_data["state"]["id"]),
        "subsidiary_id": subsidiary_session,
        "cat_language_id": "", 
        "cat_customer_category_id": customer_categoty,
        "cat_inventory_type_id": customer_inventory,
        "cat_customer_classification_id": customer_classification,
        "customer_email_1": context["email"],
        "customer_email_2": "",
        "customer_phone_1": "",
        "customer_phone_2": "",
        "fundation_date": "",
        "cat_cofepris_area_id": "", 
        "cofepris_permission_number": 0, 
        "customer_parent_id": "", 
        "customer_special": 0,
        "customer_diamond": 0,
        "is_national": 1, 
        "cat_industry_id": customer_industry, 
        "cat_commercial_type_id": "",
        "cat_scope_type_id": "",
        "sales_name": customer_name,
        "tax_id": "",
        "fiscal_name": customer_name,
    }

    shared_customer = {
        "shared_customer_id": str(uuid7()),
        "customer_id": customer_id,
        "subsidiary_id": subsidiary_session,
        "reference_key": "",
        "object_status_id": StatusClient.ACTIVO.value,
        "corporative": 0
    }

    customer_accounts = {
        "customer_account_id": str(uuid7()),
        "customer_id": customer_id,
        "account_group_sap_id": customer_account_group,
        "account_sap": "0",
        "associated_account": customer_associated_account,
        "account_sap_final":"",
        "object_status_id": Generico.ACTIVO.value
    }

    customer_names = {
        "customer_name_id": customer_name_id,
        "customer_id": customer_id,
        "name": customer_name,
        "short_name": "",
        "long_name": customer_name,
        "rfc": rfc,
        "subsidiary_id": subsidiary_session,
        "object_status_id": StatusCustomerNames.ACTIVO.value
    }

    regimes = {
        "name": customer_name,
        "short_name": "",
        "long_name": customer_name,
        "cat_regimenfiscal_sat_id": str(regimenfiscal_data.cat_regimenfiscal_sat_id),
        "regimenfiscal_sat": regimen_fiscal,
        "object_status_id": str(regimenfiscal_data.object_status_id),
        "external_id": ""
    }

    customer_names_preference = {
        "customer_names_preference_id": str(uuid7()),
        "customer_name_id": customer_name_id,
        "customer_id": customer_id,
        "subsidiary_id": subsidiary_session 
    }

    customer_address = {
        "customer_address_id": customer_address_id,
        "customer_name_id": customer_name_id,
        "name": customer_name,
        "street": street,
        "outdoor_number": outdoor_number if outdoor_number else "S/N",
        "indoor_number": indoor_number,
        "subsidiary_id": subsidiary_session,
        "cat_zip_id": str(address_data["zip_code"]["id"]),
        "cat_city_id": str(address_data["city"]["id"]),
        "cat_state_id": str(address_data["state"]["id"]),
        "cat_country_id": str(address_data["country"]["id"]),
        "cat_municipality_id": str(address_data["municipality"]["id"]),
        "cat_neighborhood_id": str(address_data["neighborhood"]["id"]),
        "cat_region_id": str(address_data["country"]["cat_region_id"]),
    }

    result = {
        "customer": customer,
        "contacts": [],
        "customer_contacts": [],
        "contact_documents_checklist": [],
        "customer_accounts": [customer_accounts],
        "shared_customer": shared_customer,
        "customer_documents_checklist": [],
        "customer_names": customer_names,
        "regimes":[regimes],
        "customer_names_preference": customer_names_preference,
        "customer_address": customer_address,
    }

    if not result:
        raise ValueError("No se pudo construir el JSON del cliente. Verifique los datos de entrada.")
    return [result]

def build_data_customer(customer_data, customer_info):
    customer = customer_data["customer"]
    customer_names = customer_data["customer_names"]
    customer_address = customer_data["customer_address"]
    result = {
        "object_status_id": None,
        "reference_key": customer_info["reference_key"] if "reference_key" in customer_info else "",
        "name": customer["name"],
        "customer_id": customer["customer_id"],
        "short_name": customer_info["short_name"] if "short_name" in customer_info else "",
        "cie_sap": customer_info["cie_sap"] if "cie_sap" in customer_info else None,
        "customer_name_id": customer_names["customer_name_id"],
        "customer_name": customer["name"],
        "rfc": customer["rfc"],
        "street": customer_address["street"] if "street" in customer_info else "",
        "indoor_number": customer_info["indoor_number"] if "indoor_number" in customer_info else "",
        "customer_address_id": customer_address["customer_address_id"],
        "outdoor_number": customer_info["outdoor_number"] if "outdoor_number" in customer_info else "S/N",
        "country": customer_info["country"] if "country" in customer_info else "",
        "sat_key": customer_info["country_sat_key"] if "country_sat_key" in customer_info else "",
        "state": customer_info["estate"] if "estate" in customer_info else "",
        "city": customer_info["city"] if "city" in customer_info else "",
        "municipality": customer_info["municipality"] if "municipality" in customer_info else "",
        "zip_code": customer["zip_code"] if "zip_code" in customer else customer_info["zip"],
        "neighborhood": customer_info["neighborhood"] if "neighborhood" in customer_info else "",
        "regimen_fiscal": customer_info["regimen_fiscal"],
        "cat_regimenfiscal_sat_id": customer_names["cat_regimenfiscal_sat_id"] if "cat_regimenfiscal_sat_id" in customer_names else None,
        "regimenfiscal_sat": customer_info["regimen_fiscal"],
        "account_sap": customer_info["account_sap"] if "account_sap" in customer_info else "",
        "associated_account": customer_info["associated_account"] if "associated_account" in customer_info else "",
        "subsidiary_id": customer_names["subsidiary_id"],
    }
    return result

def validate_request_input_data(request, invoice, customer_info, detail_info, invoice_repo, context):
    #Validar campos requeridos
    required_request_fields = ["subsidiary", "process_type"]
    result = check_required_fields(request, required_request_fields)
    if result is not True:
        return result

    required_invoice_fields = [
        "currency", "formapago", "ri", "payment_invoice", "invoice_type", "invoice_subcat",
        "usocfdi", "metodopago", "subtotal", "total", "business_area", "serie", "exchange_rate", "requesting_user"
    ]
    result = check_required_fields(invoice, required_invoice_fields)
    if result is not True:
        return result
    
    if not invoice.get("contract"):
        required_cost_center = ["cost_center"]
        result = check_required_fields(invoice, required_cost_center)
        if result is not True:
            return result
        
        cost_center_value = invoice.get("cost_center")
        if not has_no_whitespace(cost_center_value):
            return Err("El campo 'cost_center' no debe contener espacios en blanco")

    required_customer_fields = ["rfc", "zip", "customer_name", "regimen_fiscal"]
    result = check_required_fields(customer_info, required_customer_fields)
    if result is not True:
        return result

    required_detail_fields = ["quantity", "unit_price", "producto", "medida", "concept"]
    if not detail_info:
        return Err("La lista 'invoicedetail' está vacía y es requerida")

    for index, detail in enumerate(detail_info, start=1):
        result = check_required_fields(detail, required_detail_fields)
        if result is not True:
            return Err(f"Error en invoicedetail #{index}: {result.value}")

    #Validar que request_id no esté repetido
    request_id = context.get("request_id")
    if not request_id:
        return Err("El 'request_id' no está presente en el contexto")
    if invoice_repo.verify_request_id(request_id):
        return Err(f"El request_id '{request_id}' ya está registrado en el sistema")

    #Validaciones de tipo de dato
    # Solo letras
    only_letters_fields = [
        ("currency", invoice.get("currency")),
        ("metodopago", invoice.get("metodopago")),
        ("payment_invoice", invoice.get("payment_invoice")),
        ("invoice_type", invoice.get("invoice_type")),
        ("invoice_subcat", invoice.get("invoice_subcat")),
        ("customer_name", customer_info.get("customer_name")),
    ]
    for field_name, value in only_letters_fields:
        if not is_alpha_string(value):
            return Err(f"El campo '{field_name}' debe contener solo letras")

    #Solo números positivos
    numeric_fields = [
        ("formapago", invoice.get("formapago")),
        ("ri", invoice.get("ri")),
        ("regimen_fiscal", customer_info.get("regimen_fiscal")),
        ("exchange_rate", invoice.get("exchange_rate")),
    ]
    for field_name, value in numeric_fields:
        if not is_numeric_string(value):
            return Err(f"El campo '{field_name}' debe ser un número válido y mayor a 0")

    # Código postal
    if not is_valid_postal_code(customer_info.get("zip")):
        return Err("El campo 'zip' debe ser un código postal válido de 5 dígitos")

    # Validación de campos numéricos en invoicedetail
    for index, detail in enumerate(detail_info, start=1):
        for field in [("quantity", detail.get("quantity")), ("unit_price", detail.get("unit_price")), ("producto", detail.get("producto"))]:
            field_name, value = field
            if not is_positive_numeric(value):
                return Err(f"El campo '{field_name}' en invoicedetail #{index} debe ser un número válido y mayor a 0")
    return True