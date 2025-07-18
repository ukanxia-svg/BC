from application.actions.custom_action import register_action
from domain.utils.replace_to_str import to_uuid, transform_result
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager
from uuid_extensions import uuid7
import pendulum
from domain.repositories.electronic_postmark.electronic_postmark import (
    ElectronicPostmarkRepository,
)
from domain.utils.constants import SCHEMA_BILLING
from application.events_manager import DOMAIN_EVENTS
from infrastructure.no_sql_session import NoSQLSessionManager
from domain.utils.status_enums import Generico, Taxes
from domain.utils.constants import CatRegimenfiscalSat, CatDocumentTypes, ErrorCode, Subsidiaries, TZ
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.catalogs.catalogs_repository import CatalogsRepository
from domain.repositories.invoice.invoice_request_repository import InvoiceRequestRepository
from domain.repositories.Contract.contract import ContractRepository
from domain.repositories.mongo.mongo_manager import MongoManger
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.repositories.base_repository import BaseRepository
from domain.utils.response_message import OkMessage
from domain.repositories.companies.company import CompanyRepository
from domain.repositories.catalogs.cat_countries import CatCountriesRepository
from domain.repositories.catalogs.cat_cities import CatCitiesRepository
from domain.repositories.catalogs.cat_neighborhoods import CatNighborhoodsRepository
from domain.repositories.catalogs.cat_zips import CatZipsRepository
from domain.repositories.catalogs.cat_states import CatStatesRepository
from domain.entities.filter import FilterContract, FilterInvoicesBatch
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.utils.batch_billing.build_invoice.normalize_builder_invoice import normalize_invoice_request_input
from result import Err, Ok
import logging
logger = logging.getLogger(__name__)

@register_action("billing-collect.invoice-request.create.in")
def invoice_request_create(data, context):
    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager=session_manager)
        cat_repository = CatalogsRepository(session_manager=session_manager)
        postmark_repository = ElectronicPostmarkRepository(session_manager=session_manager)
        invoice_repo = InvoiceRequestRepository(session=session_manager.session)
        repository = BaseRepository(model=None, session=session_manager.session)
        contract_repository = ContractRepository(session_manager=session_manager)
        company_repository = CompanyRepository(model=None, session=session_manager)
        cat_tax_repository = CatTaxesRepository(model=None, session=session_manager)
        countries_repo = CatCountriesRepository(session_manager)
        states_repo = CatStatesRepository(session_manager)
        cities_repo = CatCitiesRepository(session_manager)
        neighborhood_repo = CatNighborhoodsRepository(session_manager)
    
        for request in data.get("invoice_request", []):
            for invoice in request.get("invoice", []):

                logger.error(f"data: {str(invoice)}") 
                customer_info = invoice.get("customer", [{}])[0]

                rfc = customer_info.get("rfc", "").upper()
                zip = customer_info.get("zip", "").upper()
                customer_name = customer_info.get("customer_name", "").upper()
                street = customer_info.get("street", "").upper()
                outdoor_number = customer_info.get("outdoor_number", "").upper()
                indoor_number = customer_info.get("indoor_number", "").upper()
                country = customer_info.get("country", "").upper()
                state = customer_info.get("estate", "").upper()
                city = customer_info.get("city", "").upper()
                municipality = customer_info.get("municipality", "").upper()
                neighborhood = customer_info.get("neigborhood", "").upper()
                regimen_fiscal = customer_info.get("regimen_fiscal", "").upper()
                
                #Comprueba que exsista el cliente conforme a los criterios y trae todos sus datos
                existing_customer = customer_repo.get_customers_complete_data_by_filters(
                    rfc, 
                    zip, 
                    customer_name 
                )
                invoice_data_id = None
                if not existing_customer:
                    #Si no existe el cliente, manda a crear un nuevo cliente
                    client_new = data_client_new(
                        context, 
                        rfc,
                        zip,
                        customer_name,
                        country,
                        state,
                        street,
                        outdoor_number,
                        indoor_number,
                        city,
                        municipality,
                        neighborhood,
                        regimen_fiscal,
                        repository,
                        invoice_repo
                    )

                    customer_data = client_new[0]
                    customer_buld = build_data_customer(customer_data, customer_info)
                    invoice_data_id = invoice_repo.save_invoice_request_to_db(request, invoice, customer_buld, session_manager, context)
                    DOMAIN_EVENTS[context["event"]][2]["data"] = deep_type_to_string(client_new[0])
                    continue
                else:
                    #guarda los datos del cliente existente
                    invoice_data_id = invoice_repo.save_invoice_request_to_db(request, invoice, existing_customer, session_manager, context)
                    #trae todos los datos de la Base  de Datos
                    invoice_complete = invoice_repo.get_full_invoice_request_data(invoice_data_id)
                    if invoice_complete:
                        #reagrupa y acomoda los datos para crear el json y timbrado
                        regrouped_data = build_regrouped_data_from_db(
                            invoice_complete.get("invoice",[]),
                            invoice_complete.get("customer",[]),
                            invoice_complete.get("details",[]),
                            invoice_complete.get("related_cfdis", []),
                            cat_repository,
                            postmark_repository,
                            repository,
                            contract_repository,
                            company_repository,
                            cat_tax_repository,
                            cities_repo,
                            neighborhood_repo,
                            countries_repo,
                            states_repo,
                            context
                        )
                        #se manda a crear el json y a timbrar la factura 
                        enriched_invoice = normalize_invoice_request_input(regrouped_data, context, type_process="02")
                        logger.error(f"despues del normalize billing-collect.invoice-request.create.in")
                        if isinstance(enriched_invoice, Err):
                            error_info = {
                                "error": f"Error al construir la factura para el RFC {rfc}",
                                "details": str(enriched_invoice.value)
                            }
                            raise ValueError(f"Error: {error_info}")
                        else:
                            #Guarda el json proveniente del normalize en MongoDB    
                            with NoSQLSessionManager(SCHEMA_BILLING) as session:
                                mongo_repo = MongoManger(session)
                                mongo_repo.save_json_into_mongo(enriched_invoice["data"])
        return Ok(OkMessage.SUCCESSFUL_OPERATION.value)

@register_action("billing-collect.invoice-request.update.in")
def invoice_request_update(data, context):
    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager=session_manager)
        invoice_repo = InvoiceRequestRepository(session=session_manager.session)
        cat_repository = CatalogsRepository(session_manager=session_manager)
        postmark_repository = ElectronicPostmarkRepository(session_manager=session_manager)
        repository = BaseRepository(model=None, session=session_manager.session)
        contract_repository = ContractRepository(session_manager=session_manager)
        company_repository = CompanyRepository(model=None, session=session_manager)
        cat_tax_repository = CatTaxesRepository(model=None, session=session_manager)
        countries_repo = CatCountriesRepository(session_manager)
        states_repo = CatStatesRepository(session_manager)
        cities_repo = CatCitiesRepository(session_manager)
        neighborhood_repo = CatNighborhoodsRepository(session_manager)

        customer_data = invoice_repo.verify_customer_id(data.get("customer_id"))
        invoice_data_id = customer_data.invoice_request_id
        rfc = customer_data.rfc
        zip = customer_data.zip
        customer_name = customer_data.customer_name

        existing_customer = customer_repo.get_customers_complete_data_by_filters(
            rfc, 
            zip, 
            customer_name
        )
        if not existing_customer:
            raise ValueError(f"Cliente aun no registrado o no registrado correctamente")
        else:
            invoice_repo.update_invoice_request_with_customer(invoice_data_id, existing_customer)
            invoice_complete = invoice_repo.get_full_invoice_request_data(invoice_data_id)
            if invoice_complete:
                regrouped_data = build_regrouped_data_from_db(
                    invoice_complete.get("invoice", []),
                    invoice_complete.get("customer", []),
                    invoice_complete.get("details", []),
                    invoice_complete.get("related_cfdis", []),
                    cat_repository,
                    postmark_repository,
                    repository,
                    contract_repository,
                    company_repository,
                    cat_tax_repository,
                    cities_repo,
                    neighborhood_repo,
                    countries_repo,
                    states_repo,
                    context
                )
            enriched_invoice = normalize_invoice_request_input(regrouped_data, context, type_process= "02")
            if isinstance(enriched_invoice, Err):
                error_info = {
                    "error": f"Error al construir la factura para el RFC {rfc}",
                    "details": str(enriched_invoice.value)
                }
                raise ValueError(f"Error: {error_info}")
            else:
                with NoSQLSessionManager(SCHEMA_BILLING) as session:
                    mongo_repo = MongoManger(session)
                    mongo_repo.save_json_into_mongo(enriched_invoice["data"])
        return Ok(OkMessage.SUCCESSFUL_OPERATION.value)

#Funcion que se encarga de reagrupar los datos de la BD para que lo pueda interpretar la build
def build_regrouped_data_from_db(
        invoice, 
        customer, 
        details, 
        related_cfdis, 
        cat_repository, 
        postmark_repository, 
        repository,
        contract_repository, 
        company_repository, 
        cat_tax_repository,
        cities_repo,
        neighborhood_repo,
        countries_repo,
        states_repo,
        context
    ):
    periodicidad_data = cat_repository.get_cat_periodicidad_data_by_periodicidad_sat(invoice.gp_periodicidad_sat)
    meses_data = cat_repository.get_cat_meses_data_by_meses_sat(invoice.gp_meses_sat)
    regimenfiscal_id = repository.get_data_by_regimenfiscal(CatRegimenfiscalSat, details[0].ct_regimenfiscal)
    payment_invoice_data = repository.find_data_by_name(CatPaymentInvoice, invoice.payment_invoice)
    filter_company = FilterInvoicesBatch(short_name=invoice.business_area, cat_series=invoice.serie ,ri=invoice.ri)
    company_data = company_repository.get_company_by_invoice_batch(filter_company)
    state_data = states_repo.get_cat_state_invoice_request(customer.state)
    cities_data = cities_repo.get_city_invoice_request(customer.city)
    neighborhood_data = neighborhood_repo.get_cat_neighborhood_invoice_request(customer.neighborhood)
    countries_data = countries_repo.get_cat_countries_invoice_request(customer.country)
    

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
        "outdoor_number": customer.outdoor_number or "",
        "indoor_number": customer.indoor_number or "",
        "neighborhood": neighborhood_data.name if neighborhood_data else customer.neighborhood or "",
        "borough": customer.municipality or "",
        "locality": cities_data.name if cities_data else customer.city,
        "state": state_data.name if state_data else customer.state,
        "zip_code": customer.zip or "",
        "country": countries_data.name if countries_data else customer.country,
        "country_sat_key": customer.country_sat_key or "",
        "city": cities_data.name if cities_data else customer.city,
        "municipality": customer.municipality or "",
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
        filter_tax = FilterInvoicesBatch(subsidiary_id=Subsidiaries.NACIONAL.value,cat_type_tax_id=Taxes.IEPS.value,tax_number=detail.ieps_tax_number)
        ieps_result = cat_tax_repository.get_tax_by_subsidiary(filter_tax)
        ieps_data = transform_result(ieps_result)
        filter_tax = FilterInvoicesBatch(subsidiary_id=Subsidiaries.NACIONAL.value,cat_type_tax_id=Taxes.IEPS.value,tax_number="0")
        withheld_result = cat_tax_repository.get_tax_by_subsidiary(filter_tax)
        withheld_data = transform_result(withheld_result)
        invoice_detail_data = {
                "quantity": detail.quantity or "",
                "unit_price": str(detail.unit_price) if detail.unit_price else "0",
                "discount": str(detail.discount) if detail.discount else "0",
                "producto": detail.producto or "",
                "medida":detail.medida or "",
                "concept": detail.concept or "",
                "cost_center": detail.cost_center or "",
                "ieps_amount": detail.ieps_tax_number or "",
                "ieps_cat_taxes_id": ieps_data["cat_tax_id"] if ieps_data else "",
                "iva_amount_withheld": "0",
                "withheld_iva_cat_taxes_id": withheld_data["cat_tax_id"] if withheld_data else "",
                "cuenta_predial_numero": detail.cuenta_predial_numero or "",
            }
        if detail.ct_rfc and detail.ct_name and detail.ct_regimenfiscal and detail.ct_cp:
            data_cuenta_terceros = {
                "invoice_cuenta_terceros_id": uuid7(),
                "rfc": detail.ct_rfc,
                "name": detail.ct_name,
                "cp": detail.ct_cp,
                "cat_regimenfiscal_sat_id": regimenfiscal_id.cat_regimenfiscal_sat_id,
            }
            invoice_detail_data["invoice_cuenta_terceros"] = data_cuenta_terceros
        invoice_detail.append(invoice_detail_data)       
    invoice_data = {
        "subsidiary_id": to_uuid(invoice.subsidiary),
        "date_request": invoice.date_request.isoformat(),
        "invoice_id": str(invoice.invoice_id),
        "process_type": invoice.process_type or "00",
        "customer": [existing_customer],
        "iva_tax_number": invoice.iva_tax_number,
        "cost_center": invoice.cost_center,
        "currency": invoice.currency,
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
        "subtotal": str(invoice.subtotal),
        "total": str(invoice.total),
        "discount": str(invoice.discount),
        "gp_year": invoice.gp_year,
        "gp_periodicidad_sat": invoice.gp_periodicidad_sat,
        "gp_meses_sat": invoice.gp_meses_sat,
        "business_area": invoice.business_area,
        "business_area_id": company_data["business_area_id"],
        "sender_address_id": company_data["sender_address_id"],
        "serie_value": company_data["series_short_name"],
        "zip_code_company": company_data["zip_code"],
        "company_id": company_data["company_id"],
        "cat_serie_id": company_data["cat_serie_id"],
        "serie": invoice.serie,
        "serial_number": invoice.serial_number,
        "invoicedetail": invoice_detail,
        "format_stamp": True,
        "request_input_id": context["request_id"] if context.get("request_id") else None,
    }
    if customer.rfc == 'XAXX010101000':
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
        try:
            value = invoice.gp_periodicidad_sat
            if str(value).isdigit() and int(value) == 5 or "5" in str(value):
                existing_customer["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.INCORPORACIÓN_FISCAL.value
                existing_customer["regimen_fiscal_value"] = "621"
                invoice_data["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.INCORPORACIÓN_FISCAL.value
            else:
                existing_customer["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.SIN_OBLIGACIONES_FISCALES.value
                existing_customer["regimen_fiscal_value"] = "616"
                invoice_data["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.SIN_OBLIGACIONES_FISCALES.value
        except:
            Exception(f"Valor no válido en gp_periodicidad_sat: {invoice.gp_periodicidad_sat}")
        invoice_data["general_public"] = general_public
    if related_cfdis:
        related_data = postmark_repository.get_customer_from_electronic_postmark(related_cfdis[0].related_invoice, CatDocumentTypes.FACTURA.value)
        if related_data and customer.customer_id and str(related_data.customer_id) == str(customer.customer_id):
            tiporelacion_data = cat_repository.get_tiporelacion_by_tiporelacion_sat(related_cfdis[0].relation_type)
            if tiporelacion_data and int(related_cfdis[0].relation_type) != 1:
                invoice_relation = []
                for r in related_cfdis:
                    invoice_relation.append({
                        "clave_tipo_relacion_sat": r.relation_type,
                        "uuid_postmark_related":r.related_invoice,
                        "cfdi_relationship_id": uuid7(),
                        "document_id": invoice.invoice_id,
                        "related_document_id": related_data.cfdi_id,
                        "cat_document_type_id": CatDocumentTypes.FACTURA.value,
                        "date": pendulum.now(TZ).start_of("day"),
                        "cat_tiporelacion_sat_id": tiporelacion_data.cat_tiporelacion_sat_id,
                        "object_status_id": tiporelacion_data.object_status_id,
                        "is_cancellation": int(r.relation_type) != 7,
                    })
                invoice_data["related_cfdis"] = invoice_relation
            else:
                raise Exception (f"{ErrorCode.INVALID_RELATION.value}")
        else:
            raise Exception (f"{ErrorCode.DIFFERENT_CLIENT.value}")
    if invoice.contract:
        filter_contract = FilterContract(customer_id=customer.customer_id ,short_name=invoice.contract)
        contract_id = contract_repository.get_contract_for_request(filter_contract)
        if contract_id:
            contracts = []
            contracts.append({
                "contract_id": contract_id,
                "contract_invoice_id": uuid7(),
                "invoice_id": invoice.invoice_id,
                "amount_to_bill": invoice.subtotal,
                "percentage": "100",  
                "total_amount": invoice.total,
                "object_status_id": Generico.ACTIVO.value
            })  
        else:
            raise Exception(f"No se encontro un Contrato Id")     
        invoice_data["contracts"] = contracts
    regrouped_data = {
        "invoice_request": [
            {      
                "invoice": [invoice_data]
            }
        ]
    }
    return regrouped_data 

def data_client_new(
    context, 
    rfc,
    zip,
    customer_name,
    country,
    state,
    street,
    outdoor_number,
    indoor_number,
    city,
    municipality,
    neighborhood,
    regimen_fiscal,
    repository,
    invoice_repo
):
    date = pendulum.now(tz=TZ)
    regimenfiscal_data = repository.get_data_by_regimenfiscal(CatRegimenfiscalSat, regimen_fiscal)
    address_data = invoice_repo.get_address_customer_ids(country, state, zip, city, municipality, neighborhood)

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
        "cat_customer_type_id": "",
        "cat_region_id": str(address_data["country"]["cat_region_id"]),
        "cat_country_id": str(address_data["country"]["id"]),
        "cat_state_id": str(address_data["state"]["id"]),
        "cat_language_id": "",
        "cat_customer_category_id": "",
        "cat_inventory_type_id": "",
        "cat_customer_classification_id": "",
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
        "cat_industry_id": "",
        "cat_commercial_type_id": "",
        "cat_scope_type_id": "",
        "sales_name": customer_name,
        "tax_id": ""
    }

    shared_customer = {
        "shared_customer_id": str(uuid7()),
        "customer_id": customer_id,
        "subsidiary_id": Subsidiaries.NACIONAL.value,
        "reference_key": "",
        "object_status_id": Generico.ACTIVO.value,
        "cat_customer_type_id": "",
        "corporative": 0
    }

    customer_names = {
        "customer_name_id": customer_name_id,
        "customer_id": customer_id,
        "name": customer_name,
        "short_name": "",
        "long_name": customer_name,
        "rfc": rfc,
        "subsidiary_id": Subsidiaries.NACIONAL.value,
        "object_status_id": Generico.ACTIVO.value,
        "external_id": "",
        "capital_regime": ""
    }

    customer_names_preference = {
        "customer_names_preference_id": str(uuid7()),
        "customer_name_id": customer_name_id,
        "customer_id": customer_id,
        "subsidiary_id": Subsidiaries.NACIONAL.value
    }

    customer_names_regimen = [{
        "created_by": context["email"],
        "updated_by": context["email"],
        "created_at": date.isoformat(),
        "updated_at": date.isoformat(),
        "customer_names_regimen_id": str(uuid7()),
        "customer_name_id": customer_name_id,
        "cat_regimenfiscal_sat_id": str(regimenfiscal_data.cat_regimenfiscal_sat_id)
    }]

    customer_address = {
        "created_by": context["email"],
        "updated_by": context["email"],
        "created_at": date.isoformat(),
        "updated_at": date.isoformat(),
        "name": customer_name,
        "short_name": "",
        "long_name": "",
        "customer_address_id": customer_address_id,
        "cat_customer_address_type_id": "0190603f-7e15-7e9e-962a-198d495f33ea",
        "object_status_id": Generico.ACTIVO.value,
        "customer_name_id": customer_name_id,
        "cat_region_id": str(address_data["country"]["cat_region_id"]),
        "cat_country_id": str(address_data["country"]["id"]),
        "cat_state_id": str(address_data["state"]["id"]),
        "cat_city_id": str(address_data["city"]["id"]),
        "cat_municipality_id": str(address_data["municipality"]["id"]),
        "cat_zip_id": str(address_data["zip_code"]["id"]),
        "cat_neighborhood_id": str(address_data["neighborhood"]["id"]),
        "subsidiary_id": Subsidiaries.NACIONAL.value,
        "numinside": indoor_number,
        "numoutside": outdoor_number,
        "street": street,
        "phone_1": "",
        "phone_2": "",
        "email_1": "",
        "email_2": "",
        "external_id": ""
    }

    customer_address_preference = {
        "created_by": context["email"],
        "updated_by": context["email"],
        "created_at": date.isoformat(),
        "updated_at": date.isoformat(),
        "customer_address_preference_id": str(uuid7()),
        "customer_name_id": customer_name_id,
        "customer_address_id": customer_address_id,
        "subsidiary_id": Subsidiaries.NACIONAL.value
    }

    result = {
        "customer": customer,
        "shared_customer": shared_customer,
        "contacts": [],
        "customer_contacts": [],
        "customer_accounts": [],
        "customer_names": customer_names,
        "customer_names_preference": customer_names_preference,
        "customer_names_regimen": customer_names_regimen,
        "customer_documents_checklist": [],
        "contact_documents_checklist": [],
        "customer_address": customer_address,
        "customer_address_preference": customer_address_preference,
        "customer_hierarchy_subsidiary": "",
        "legal_representative_customer": "",
        "customer_document_csf": {}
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
        "street": customer_address["street"],
        "indoor_number": customer_info["indoor_number"] if "indoor_number" in customer_info else "",
        "customer_address_id": customer_address["customer_address_id"],
        "outdoor_number": customer_info["outdoor_number"],
        "country": customer_info["country"],
        "sat_key": customer_info["country_sat_key"] if "country_sat_key" in customer_info else "",
        "state": customer_info["estate"],
        "city": customer_info["city"],
        "municipality": customer_info["municipality"] if "municipality" in customer_info else "",
        "zip_code": customer["zip_code"],
        "neighborhood": customer_info["neigborhood"],
        "regimen_fiscal": customer_info["regimen_fiscal"],
        "cat_regimenfiscal_sat_id": customer_names["cat_regimenfiscal_sat_id"] if "cat_regimenfiscal_sat_id" in customer_names else None,
        "regimenfiscal_sat": customer_info["regimen_fiscal"],
        "account_sap": customer_info["account_sap"] if "account_sap" in customer_info else "",
        "associated_account": customer_info["associated_account"] if "associated_account" in customer_info else "",
        "subsidiary_id": customer_names["subsidiary_id"],
    }
    return result