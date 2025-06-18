from application.actions.custom_action import register_action
from domain.utils.replace_to_str import replace_to_str
from infrastructure.session_manager import SessionManager
from datetime import datetime
from domain.entities.invoice.invoice_request import InvoiceRequest, InvoiceRequestDetail, InvoiceRequestRelation, InvoiceRequestCustomer
from uuid_extensions import uuid7
import uuid
import pendulum
from bson import Binary
from bson.binary import STANDARD
from domain.repositories.electronic_postmark.electronic_postmark import (
    ElectronicPostmarkRepository,
)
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
from infrastructure.no_sql_session import NoSQLSessionManager
from domain.utils.constants import SCHEMA_BILLING
from domain.utils.response_message import OkMessage
from domain.repositories.companies.company import CompanyRepository
from domain.entities.filter import FilterContract, FilterInvoicesBatch
from domain.utils.batch_billing.build_invoice.normalize_builder_invoice import normalize_invoice_request_input
from result import Err, Ok
from sqlmodel import select

@register_action("billing-collect.invoice-request.create.in")
def invoice_request_create(data, context):
    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager=session_manager)
        cat_repository = CatalogsRepository(session_manager=session_manager)
        postmark_repository = ElectronicPostmarkRepository(session_manager=session_manager)
        repository = BaseRepository(model=None, session=session_manager.session)
        contract_repository = ContractRepository(session_manager=session_manager)
        company_repository = CompanyRepository(model=None, session=session_manager)
        cat_tax_repository = CatTaxesRepository(model=None, session=session_manager)

        for request in data.get("invoice_request", []):
            for invoice in request.get("invoice", []):
                customer_info = invoice.get("customer", [{}])[0]
                
                rfc = customer_info.get("rfc")
                zip = customer_info.get("zip")
                customer_name = customer_info.get("customer_name")
                street = customer_info.get("street")
                outdoor_number = customer_info.get("outdoor_number")
                country = customer_info.get("country")
                state = customer_info.get("estate")
                city = customer_info.get("city")
                neighborhood = customer_info.get("neighborhood")
                
                #Comprueba que exsista el cliente conforme a los criterios y trae todos sus datos
                existing_customer = customer_repo.get_customers_complete_data_by_filters(
                    rfc, 
                    zip, 
                    customer_name, 
                    street, 
                    outdoor_number, 
                    country, 
                    state, 
                    city, 
                    neighborhood
                )

                invoice_data_id = None
                if not existing_customer:
                    invoice_data_id = save_invoice_request_to_db(request, invoice, customer_info, session_manager, context)
                    print(f"Cliente no encontrado, registrando: {invoice_data_id} se manda a crear cliente ")
                    #aqui se manda a crear el ciente nuevo
                    continue
                else:
                    invoice_data_id = save_invoice_request_to_db(request, invoice, existing_customer, session_manager, context)
                    print(f"Datos completos de la solicitud de factura: {invoice_data_id}")

                    #trae todos los datos de la Base  de Datos
                    invoice_complete = get_full_invoice_request_data(invoice_data_id, session_manager.session)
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
                            cat_tax_repository
                        )

                        #se manda a crear el json y a timbrar la factura 
                        enriched_invoice = normalize_invoice_request_input(regrouped_data, context, type_process= "02")
                        if isinstance(enriched_invoice, Err):
                            error_info = {
                                "error": f"Error al construir la factura para el RFC {rfc}",
                                "details": str(enriched_invoice.value)
                            }
                            raise ValueError(f"Error: {error_info}")
                        else:
                            #Guarda el json proveniente del normalize en MongoDB       
                            save_json_into_mongo(enriched_invoice["data"])
        return Ok(f"pedro es ")

@register_action("Nombre del registro para escuchar clientes nuevos")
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

        for customer in data.get("customer",[]):
            invoice_data_id = customer.get("invoice_request_id")
            
            rfc = customer.get("rfc")
            zip = customer.get("zip")
            customer_name = customer.get("customer_name")
            street = customer.get("street")
            outdoor_number = customer.get("outdoor_number")
            country = customer.get("country")
            state = customer.get("estate")
            city = customer.get("city")
            neighborhood = customer.get("neighborhood")

            existing_customer = customer_repo.get_customers_complete_data_by_filters(
                rfc, 
                zip, 
                customer_name, 
                street, 
                outdoor_number, 
                country, 
                state, 
                city, 
                neighborhood
            )
            
            if not existing_customer:
                raise ValueError(f"Cliente aun no registrado o no registrado correctamente")
            else:
                invoice_repo.update_invoice_request_with_customer(invoice_data_id, existing_customer)
                print(f"Actializando BD de customer: {invoice_data_id}")

                invoice_complete = get_full_invoice_request_data(invoice_data_id, session_manager.session)
                if invoice_complete:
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
                            cat_tax_repository
                        )

                    enriched_invoice = normalize_invoice_request_input(regrouped_data, context, type_process= "02")
                    if isinstance(enriched_invoice, Err):
                        error_info = {
                            "error": f"Error al construir la factura para el RFC {rfc}",
                            "details": str(enriched_invoice.value)
                        }
                        raise ValueError(f"Error: {error_info}")
                    else:
                        save_json_into_mongo(enriched_invoice["data"])
        return Ok(OkMessage.SUCCESSFUL_OPERATION.value)
   
#Funcion para guardar el Json en MongoDB
def save_json_into_mongo(data_result):
    with NoSQLSessionManager(SCHEMA_BILLING) as session_manager:
        repository = MongoManger(session_manager)
        invoice_id = to_uuid(data_result[0]["invoice"][0]["invoice_id"]) 
        document = convert_uuids_to_str(data_result[0])
        document["_id"] = Binary.from_uuid(invoice_id, uuid_representation=STANDARD)
        repository.insert_one("invoice_request", document)      
        return Ok(OkMessage.SUCCESSFUL_OPERATION.value)

#Funcion que se encarga de extraer los datos de la BD 
def get_full_invoice_request_data(invoice_request_id: str, session):

    invoice = session.exec(
        select(InvoiceRequest).where(InvoiceRequest.invoice_request_id == invoice_request_id)
    ).first()

    customer = session.exec(
        select(InvoiceRequestCustomer).where(InvoiceRequestCustomer.invoice_request_id == invoice_request_id)
    ).first()

    details = session.exec(
        select(InvoiceRequestDetail).where(InvoiceRequestDetail.invoice_request_id == invoice_request_id)
    ).all()

    related_cfdis = session.exec(
        select(InvoiceRequestRelation).where(InvoiceRequestRelation.invoice_request_id == invoice_request_id)
    ).all()

    return {
        "invoice": invoice,
        "customer": customer,
        "details": details,
        "related_cfdis": related_cfdis,
    }

#Funcion que se encarga de Guardar la data en BD
def save_invoice_request_to_db(request, invoice, exist_customer,session_manager, context):
    now = datetime.utcnow()
    invoice_request_id = str(uuid7())
    invoice_id = str(uuid7())

    invoice_request = InvoiceRequest(
        invoice_request_id=invoice_request_id,
        invoice_id=invoice_id,
        request_id=context["request_id"],
        subsidiary=request.get("subsidiary"),
        date_request=request.get("date_request"),
        process_type=request.get("process_type", "NORMAL"),
        iva_tax_number=invoice.get("iva_tax_number"),
        cost_center=invoice.get("cost_center"),
        currency=invoice.get("currency"),
        formapago=invoice.get("formapago"),
        ri=invoice.get("ri"),
        contract=invoice.get("contract",""),
        exchange_rate=invoice.get("exchange_rate"),
        payment_invoice=invoice.get("payment_invoice"),
        invoice_type=invoice.get("invoice_type"),
        invoice_subcat=invoice.get("invoice_subcat"),
        operation_class=invoice.get("operation_class"),
        requesting_user=invoice.get("requesting_user"),
        usocfdi=invoice.get("usocfdi"),
        metodopago=invoice.get("metodopago"),
        gp_year=invoice.get("gp_year"),
        gp_periodicidad_sat=invoice.get("gp_periodicidad_sat"),
        gp_meses_sat=invoice.get("gp_meses_sat"),
        business_area=invoice.get("business_area"),
        serie=invoice.get("serie"),
        serial_number=invoice.get("serial_number"),
        subtotal=invoice.get("subtotal"),
        total=invoice.get("total",""),
        discount=invoice.get("discount",""),
        created_by="system",
        updated_by="system",
        created_at=now,
        updated_at=now,
    )
    session_manager.session.add(invoice_request)

    for detail in invoice.get("invoicedetail", []):
        session_manager.session.add(InvoiceRequestDetail(
            invoice_request_detail_id=str(uuid7()),
            invoice_request_id=invoice_request_id,
            invoice_id=invoice_id,
            quantity=detail.get("quantity"),
            unit_price=detail.get("unit_price"),
            discount=detail.get("discount"),
            producto=detail.get("producto"),
            medida=detail.get("medida"),
            concept=detail.get("concept"),
            cost_center_id=detail.get("cost_center"),
            ieps_tax_number=detail.get("ieps_tax_number",""),
            cuenta_predial_numero=detail.get("cuenta_predial_numero",""),
            ct_rfc=detail.get("ct_rfc",""),
            ct_name=detail.get("ct_name", ""),
            ct_regimenfiscal=detail.get("ct_regimenfiscal", ""),
            ct_cp=detail.get("ct_cp", ""),
            created_by="system",
            updated_by="system",
            created_at=now,
            updated_at=now,
        ))

    for relation in invoice.get("related_cfdis", []):
        session_manager.session.add(InvoiceRequestRelation(
            invoice_request_relation_id=str(uuid7()),
            invoice_request_id=invoice_request_id,
            relation_type=relation.get("tiporelacion_sat"),
            related_invoice=relation.get("related_invoice"),
            created_by="system",
            updated_by="system",
            created_at=now,
            updated_at=now,
        ))

    customer = exist_customer
    session_manager.session.add(InvoiceRequestCustomer(
        invoice_request_customer_id=str(uuid7()),
        invoice_request_id=invoice_request_id,
        invoice_id=invoice_id,
        customer_address_id=customer.get("customer_address_id",None),
        customer_name_id=customer.get("customer_name_id",None),
        customer_id=customer.get("customer_id",None),
        cat_regimenfiscal_sat_id=customer.get("cat_regimenfiscal_sat_id",None),
        rfc=customer.get("rfc",""),
        short_name=customer.get("short_name",""),
        name=customer.get("name",""),
        zip=customer.get("zip_code",""),
        street=customer.get("street",""),
        indoor_number=customer.get("indoor_number",""),
        outdoor_number=customer.get("outdoor_number",""),
        country=customer.get("country",""),
        state=customer.get("state",""),
        locality=customer.get("locality",""),
        neighborhood=customer.get("neighborhood",""),
        reference_key=customer.get("reference_key",""),
        customer_name=customer.get("customer_name",""),
        account_sap=customer.get("account_sap",""),
        associated_account=customer.get("associated_account",""),
        object_status_id=customer.get("object_status_id",None),
        subsidiary_id=customer.get("subsidiary_id", None),
        municipality=customer.get("municipality",""),
        city=customer.get("city",""),
        country_sat_key=customer.get("sat_key",""),
        usocfdi_sat=invoice.get("usocfdi_sat",""),
        regimen_fiscal_value=customer.get("regimenfiscal_sat",""),
        regimenfiscal_sat=customer.get("regimenfiscal_sat",""),
        cie_sap=customer.get("cie_sap",""),
        created_by="system",
        updated_by="system",
        created_at=now,
        updated_at=now,
    ))

    return invoice_request_id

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
        cat_tax_repository
    ):
    periodicidad_data = cat_repository.get_cat_periodicidad_data_by_periodicidad_sat(invoice.gp_periodicidad_sat)
    meses_data = cat_repository.get_cat_meses_data_by_meses_sat(invoice.gp_meses_sat)
    regimenfiscal_id = repository.get_data_by_regimenfiscal(CatRegimenfiscalSat, details[0].ct_regimenfiscal)
    filter_company = FilterInvoicesBatch(short_name=invoice.business_area, cat_series=invoice.serie ,ri=invoice.ri)
    company_data = company_repository.get_company_by_invoice_batch(filter_company)

    existing_customer = {
        "customer_id": to_uuid(customer.customer_id),
        "customer_name_id": to_uuid(customer.customer_name_id),
        "customer_address_id": to_uuid(customer.customer_address_id),
        "invoice_id":invoice.invoice_id,
        "reference_key": customer.reference_key or "",
        "name": customer.name or "",
        "short_name": customer.short_name or "",
        "customer_name": customer.customer_name or "",
        "rfc": customer.rfc,
        "cie_sap": customer.cie_sap or "",
        "street": customer.street or "",
        "outdoor_number": customer.outdoor_number or "",
        "indoor_number": customer.indoor_number or "",
        "neighborhood": customer.neighborhood or "",
        "borough": customer.municipality or "",
        "locality": customer.city or "",          
        "state": customer.state or "",
        "zip_code": customer.zip or "",
        "country": customer.country or "",
        "country_sat_key": customer.country_sat_key or "",
        "city": customer.city or "",
        "municipality": customer.municipality or "",
        "regimen_fiscal": customer.regimenfiscal_sat or "",
        "regimenfiscal_sat": customer.regimenfiscal_sat or "",
        "cat_regimenfiscal_sat_id": to_uuid(customer.cat_regimenfiscal_sat_id) if customer.cat_regimenfiscal_sat_id else None,
        "account_sap": customer.account_sap or "",
        "associated_account": customer.associated_account or "",
        "object_status_id": to_uuid(customer.object_status_id),
        "subsidiary_id": to_uuid(customer.subsidiary_id)
    }

    invoice_detail = []
    for d in details:              
        filter_tax = FilterInvoicesBatch(subsidiary_id=Subsidiaries.NACIONAL.value,cat_type_tax_id=Taxes.IEPS.value,tax_number=d.ieps_tax_number)
        ieps_result = cat_tax_repository.get_tax_by_subsidiary(filter_tax)
        ieps_data = transform_result(ieps_result)

        filter_tax = FilterInvoicesBatch(subsidiary_id=Subsidiaries.NACIONAL.value,cat_type_tax_id=Taxes.IEPS.value,tax_number="0")
        withheld_result = cat_tax_repository.get_tax_by_subsidiary(filter_tax)
        withheld_data = transform_result(withheld_result)

        invoice_detail_data = {
                "quantity": d.quantity or "",
                "unit_price": d.unit_price or "",
                "discount": d.discount or "",
                "producto": d.producto or "",
                "medida":d.medida or "",
                "concept": d.concept or "",
                "cost_center": d.cost_center or "",
                "ieps_amount": d.ieps_tax_number or "",
                "ieps_cat_taxes_id": ieps_data["cat_tax_id"] if ieps_data else "",
                "iva_amount_withheld": "0",
                "withheld_iva_cat_taxes_id": withheld_data["cat_tax_id"] if withheld_data else "",
                "cuenta_predial_numero": d.cuenta_predial_numero or "",
            }
        if d.ct_rfc and d.ct_name and d.ct_regimenfiscal and d.ct_cp:
            data_cuenta_terceros = {
                "invoice_cuenta_terceros_id": uuid7(),
                "rfc": d.ct_rfc,
                "name": d.ct_name,
                "cp": d.ct_cp,
                "cat_regimenfiscal_sat_id": regimenfiscal_id.cat_regimenfiscal_sat_id,
            }
            invoice_detail_data["invoice_cuenta_terceros"] = data_cuenta_terceros

        invoice_detail.append(invoice_detail_data)
        
    invoice_data = {
        "subsidiary_id": to_uuid(invoice.subsidiary),
        "date_request": invoice.date_request.isoformat(),
        "invoice_id": str(invoice.invoice_id),
        "process_type": invoice.process_type or "NORMAL",
        "customer": [existing_customer],
        "iva_tax_number": invoice.iva_tax_number,
        "cost_center": invoice.cost_center,
        "currency": invoice.currency,
        "formapago": invoice.formapago,
        "ri": invoice.ri,
        "contract": invoice.contract,
        "exchange_rate": invoice.exchange_rate,
        "payment_invoice": invoice.payment_invoice,
        "invoice_type": invoice.invoice_type,
        "invoice_subcat": invoice.invoice_subcat,
        "operation_class": invoice.operation_class,
        "requesting_user": invoice.requesting_user,
        "usocfdi": invoice.usocfdi,
        "metodopago": invoice.metodopago,
        "subtotal":invoice.subtotal,
        "total": invoice.total,
        "discount": invoice.discount,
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
    }

    if customer.rfc == 'XAXX010101000': # XAXX010101000 - general_public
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
        if related_data and customer.customer_id and str(related_data.customer_id) == str(customer.customer_id): #"01904ccf-a4a4-78ac-957a-8d945e4c9444" para test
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
            raise Exception (f"{ErrorCode.CLIENTE_DIFERENTE.value}")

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

#Funcion para convertir valores en UUID
def to_uuid(value):
    if value and not isinstance(value, uuid.UUID):
        try:
            return uuid.UUID(str(value))
        except ValueError:
            pass
    return value 

#Funcion para convertitr UUID en String
def convert_uuids_to_str(obj):
    if isinstance(obj, dict):
        return {k: convert_uuids_to_str(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_uuids_to_str(i) for i in obj]
    elif isinstance(obj, uuid.UUID):
        return str(obj)
    else:
        return obj

def transform_result(results):
    result_list = [
        replace_to_str({column: getattr(result, column) for column in result._fields})
        for result in results
    ]
    return next(iter(result_list), None)
