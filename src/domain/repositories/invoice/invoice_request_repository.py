from sqlmodel import Session, and_, select
from datetime import datetime
from uuid_extensions import uuid7
from sqlmodel import update
import pendulum
import re
from domain.utils.constants import TZ, FormatDate
from domain.entities.invoice.invoice_request import InvoiceRequestCustomer, InvoiceRequest, InvoiceRequestDetail, InvoiceRequestRelation
from domain.entities.catalogs.cat_countries import CatCountries
from domain.entities.catalogs.cat_states import CatStates
from domain.entities.catalogs.cat_cities import CatCities
from domain.entities.catalogs.cat_municipalities import CatMunicipalities
from domain.entities.catalogs.cat_zips import CatZips
from domain.entities.catalogs.cat_neighborhoods import CatNeighborhoods
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass
from domain.entities.catalogs.cat_tax_identification import CatTaxIdentification
from domain.entities.customers.customers import Customers
from domain.entities.customers.customer_names import CustomerNames
from infrastructure.session_manager import SessionManager
import logging
import time

logger = logging.getLogger(__name__)

class InvoiceRequestRepository:
    def __init__(self, session: Session):
        self.session = session

    def verify_customer_id(self, customer_id):
        customer_query = self.session.exec(
            select(InvoiceRequestCustomer).where(InvoiceRequestCustomer.customer_id == customer_id)
        ).first()
        return customer_query
    
    def verify_invoice_id(self, cfdi_id):
        invoice_query = self.session.exec(
            select(InvoiceRequest).where(InvoiceRequest.invoice_id == cfdi_id)
        ).first()
        if invoice_query:
            request_id = str(invoice_query.request_id)
            return request_id
        return None

    def wait_for_short_name(self, customer_record, max_attempts=5, delay=1):
        """
        Espera a que el short_name sea actualizado por otro worker en la tabla CustomerNames
        Usa una nueva conexión para evitar problemas de transacciones/snapshots
        """
        # Obtener el customer_id desde el registro de InvoiceRequestCustomer
        customer_id = customer_record.customer_id
        if not customer_id:
            logger.warning(f"[FLUJO-SHORT_NAME] No se pudo obtener customer_id del registro")
            return None
            
        attempt = 0
        while attempt < max_attempts:
            # Usar una nueva sesión/conexión para ver los cambios más recientes
            with SessionManager() as fresh_session_manager:
                customer_name_from_db = fresh_session_manager.session.exec(
                    select(CustomerNames).where(CustomerNames.customer_id == customer_id)
                ).first()
                
                if customer_name_from_db and customer_name_from_db.short_name and customer_name_from_db.short_name.strip():
                    logger.info(f"[FLUJO-SHORT_NAME] short_name encontrado después de {attempt + 1} intentos con nueva conexión: '{customer_name_from_db.short_name}'")
                    return customer_name_from_db.short_name
            
            attempt += 1
            if attempt < max_attempts:
                logger.info(f"[FLUJO-SHORT_NAME] Intento {attempt}/{max_attempts}: short_name aún vacío en tabla CustomerNames (nueva conexión), esperando {delay}s...")
                time.sleep(delay)
                delay *= 1.5  # Backoff exponencial
        
        logger.warning(f"[FLUJO-SHORT_NAME] Timeout: short_name no fue actualizado en tabla CustomerNames después de {max_attempts} intentos para customer_id {customer_id}")
        return None

    def update_invoice_request_with_customer(self, invoice_request_id, customer: dict):
        now = pendulum.now(TZ)
        customer_record = self.session.exec(
            select(InvoiceRequestCustomer).where(InvoiceRequestCustomer.invoice_request_id == invoice_request_id)
        ).first()

        if not customer_record:
            raise ValueError(f" No se encontró un registro en InvoiceRequestCustomer con invoice_request_id={invoice_request_id}")

        def get_field(key, default=""):
            val = customer.get(key, default)
            return val if val not in [None, ""] else default
        
        # Validación especial para short_name: solo actualizar si viene con valor válido
        # o si ya existe en el registro (preservar existente)
        short_name_from_customer = get_field("short_name")
        logger.info(f"[FLUJO-SHORT_NAME] short_name del customer: '{short_name_from_customer}', short_name existente: '{customer_record.short_name}'")
        
        if short_name_from_customer:
            # Si viene short_name del customer, usarlo
            short_name_value = short_name_from_customer
            logger.info(f"[FLUJO-SHORT_NAME] Usando short_name del customer: '{short_name_value}'")
        elif customer_record.short_name and customer_record.short_name.strip():
            # Si ya existe en el registro, mantener el existente
            short_name_value = customer_record.short_name
            logger.info(f"[FLUJO-SHORT_NAME] Preservando short_name existente: '{short_name_value}'")
        else:
            # Si no hay short_name, intentar esperar a que otro worker lo actualice
            logger.info(f"[FLUJO-SHORT_NAME] short_name vacío, esperando a que otro worker lo actualice...")
            waited_short_name = self.wait_for_short_name(customer_record)
            
            if waited_short_name:
                short_name_value = waited_short_name
                logger.info(f"[FLUJO-SHORT_NAME] short_name obtenido después de esperar: '{short_name_value}'")
            else:
                # Si después de esperar sigue sin short_name, mantener vacío
                short_name_value = ""
                logger.info(f"[FLUJO-SHORT_NAME] No se pudo obtener short_name, manteniendo vacío")

        self.session.exec(
            update(InvoiceRequestCustomer)
            .where(InvoiceRequestCustomer.invoice_request_id == invoice_request_id)
            .values(
                usocfdi_sat=get_field("usocfdi_sat"),
                regimen_fiscal_value=get_field("regimen_fiscal"),
                short_name=short_name_value,
                cie_sap=get_field("cie_sap", ""),
                street=get_field("street", ""),
                borough=get_field("neighborhood"),
                indoor_number=get_field("indoor_number", ""),
                outdoor_number=get_field("outdoor_number", ""),
                cp=get_field("zip_code", ""),
                country_sat_key=get_field("country_sat_key", ""),
                domicilio=get_field("domicilio", ""),
                country=get_field("country", ""),
                state=get_field("state", ""),
                locality=get_field("city"),
                customer_name_id=get_field("customer_name_id"),
                customer_address_id=get_field("customer_address_id"),
                cat_regimenfiscal_sat_id=get_field("cat_regimenfiscal_sat_id"),
                customer_id=get_field("customer_id"),
                reference_key=get_field("reference_key", ""),
                customer_name=get_field("customer_name"),
                account_sap=get_field("account_sap"),
                associated_account=get_field("associated_account"),
                object_status_id=get_field("object_status_id"),
                subsidiary_id=get_field("subsidiary_id"),
                municipality=get_field("municipality", ""),
                city=get_field("city", ""),
                regimenfiscal_sat=get_field("regimenfiscal_sat", ""),
                neighborhood=get_field("neighborhood", ""),
                updated_at=now
            )
        )

    #Funcion que se encarga de extraer los datos de la BD 
    def get_full_invoice_request_data(self, invoice_request_id: str):

        invoice = self.session.exec(
            select(InvoiceRequest).where(InvoiceRequest.invoice_request_id == invoice_request_id)
        ).first()

        customer = self.session.exec(
            select(InvoiceRequestCustomer).where(InvoiceRequestCustomer.invoice_request_id == invoice_request_id)
        ).first()

        details = self.session.exec(
            select(InvoiceRequestDetail).where(InvoiceRequestDetail.invoice_request_id == invoice_request_id)
        ).all()

        related_cfdis = self.session.exec(
            select(InvoiceRequestRelation).where(InvoiceRequestRelation.invoice_request_id == invoice_request_id)
        ).all()

        return {
            "invoice": invoice,
            "customer": customer,
            "details": details,
            "related_cfdis": related_cfdis,
        }

    #Funcion que se encarga de Guardar la data en BD
    def save_invoice_request_to_db(self, request, invoice, exist_customer,session_manager, context):
        now = pendulum.now(TZ)
        invoice_request_id = str(uuid7())
        invoice_id = str(uuid7())

        invoice_request = InvoiceRequest(
            invoice_request_id=invoice_request_id,
            invoice_id=invoice_id,
            request_id=context.get("request_id"),
            subsidiary=request.get("subsidiary"),
            date_request=request.get("date_request"),
            process_type=request.get("process_type", "00"),
            iva_tax_number=invoice.get("iva_tax_number", "0.16"),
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
            subtotal=invoice.get("subtotal",""),
            total=invoice.get("total",""),
            discount=invoice.get("discount","0"),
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
                discount=detail.get("discount", "0"),
                producto=detail.get("producto"),
                medida=detail.get("medida"),
                concept=detail.get("concept"),
                cost_center_id=detail.get("cost_center"),
                ieps_tax_number=detail.get("ieps_tax_number","0"),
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
                invoice_id=invoice_id,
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
            name=customer.get("customer_name",""),
            zip=customer.get("zip_code") if customer.get("zip_code") else customer.get("zip",""),
            street=customer.get("street",""),
            indoor_number=customer.get("indoor_number",""),
            outdoor_number=customer.get("outdoor_number","S/N"),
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

    def get_address_from_zip(
            self, 
            zip_code: str, 
            neighborhood: str = None
        ):
        zip_obj = self.session.exec(
            select(CatZips).where(CatZips.zip_code == zip_code)
        ).first()
        municipality_obj = self.session.exec(
            select(CatMunicipalities).where(
                CatMunicipalities.cat_municipality_id == zip_obj.cat_municipality_id
            )
        ).first()
        city_obj = self.session.exec(
            select(CatCities).where(
                CatCities.cat_city_id == municipality_obj.cat_city_id
            )
        ).first()
        state_obj = self.session.exec(
            select(CatStates).where(
                CatStates.cat_state_id == city_obj.cat_state_id
            )
        ).first()
        country_obj = self.session.exec(
            select(CatCountries).where(
                CatCountries.cat_country_id == state_obj.cat_country_id
            )
        ).first()
        neighborhoods = self.session.exec(
            select(CatNeighborhoods).where(
                CatNeighborhoods.cat_zip_id == zip_obj.cat_zip_id
            )
        ).all()

        selected_neighborhood = None
        if neighborhood:
            for neighborhood_unique in neighborhoods:
                if neighborhood_unique.short_name.strip().lower() == neighborhood.strip().lower():
                    selected_neighborhood = neighborhood_unique
                    break
            if not selected_neighborhood:
                selected_neighborhood = neighborhoods[0] if neighborhoods else None
        else:
            selected_neighborhood = neighborhoods[0] if neighborhoods else None

        if not selected_neighborhood:
            raise ValueError(f"Colonia no encontrada para ZIP {zip_code}")

        return {
            "country": {
                "id": country_obj.cat_country_id,
                "name": country_obj.name,
                "short_name": country_obj.short_name,
                "cat_region_id": country_obj.cat_region_id
            },
            "state": {
                "id": state_obj.cat_state_id,
                "name": state_obj.name,
                "short_name": state_obj.short_name
            },
            "city": {
                "id": city_obj.cat_city_id,
                "name": city_obj.name,
                "short_name": city_obj.short_name
            },
            "municipality": {
                "id": municipality_obj.cat_municipality_id if municipality_obj.cat_municipality_id else None,
                "name": municipality_obj.name if municipality_obj else "",
                "short_name": municipality_obj.short_name if municipality_obj else ""
            },
            "zip_code": {
                "id": zip_obj.cat_zip_id,
                "code": zip_obj.zip_code
            },
            "neighborhood": {
                "id": selected_neighborhood.cat_neighborhood_id,
                "name": selected_neighborhood.name,
                "short_name": selected_neighborhood.short_name
            }
        }
    
    def get_classification_Invoice_request(self, payment_invoice: str, invoice_type: str, invoice_subcat: str, operation_class: str = None):
        payment_inv = self.session.exec(
            select(CatPaymentInvoice).where(
                CatPaymentInvoice.name == payment_invoice,
            )
        ).first()
        if not payment_inv:
            raise ValueError(f"No se encontró {payment_invoice} relacionado en el catalogo")
        invoice_type_obj = self.session.exec(
            select(CatInvoicingTypes).where(
                CatInvoicingTypes.short_name == invoice_type,
            )
        ).first()
        if not invoice_type_obj:
            raise ValueError(f"No se encontró {invoice_type} relacionado en el catalogo")
        invoice_subcat_obj = self.session.exec(
            select(CatInvoiceSubTypes).where(
                and_(
                    invoice_type_obj.cat_invoice_type_id == CatInvoiceSubTypes.cat_invoice_type_id,
                    CatInvoiceSubTypes.short_name == invoice_subcat
                )
            )
        ).first()
        if not invoice_subcat_obj:
            raise ValueError(f"No se encontró {invoice_subcat} relacionado con {invoice_type}")
        if operation_class:
            operation_class_obj = self.session.exec(
                select(CatInvoiceOperationClass).where(
                    and_(
                        invoice_subcat_obj.cat_invoice_subcategory_id == CatInvoiceOperationClass.cat_invoice_subcategory_id,
                        CatInvoiceOperationClass.short_name == operation_class
                    )
                )
            ).first()
            if not operation_class_obj:
                raise ValueError(f"No se encontró {operation_class} relacionado con {invoice_subcat}")

        return {
            "cat_payment_invoice_id": payment_inv.cat_payment_invoice_id,
            "cat_invoice_type_id": invoice_type_obj.cat_invoice_type_id,
            "cat_invoice_subcategory_id": invoice_subcat_obj.cat_invoice_subcategory_id,
            "cat_invoice_operation_class_id": operation_class_obj.cat_invoice_operation_class_id if operation_class else None
        }
    
    def get_tax_identification(self, rfc: str):
        tax_identification = FormatDate.RFC.value
        tax_identification_obj = self.session.exec(
            select(CatTaxIdentification).where(
                CatTaxIdentification.cat_tax_identification_key_id == tax_identification
            )
        ).first()
        if not tax_identification_obj:
            raise ValueError(f"No se encontró {tax_identification} relacionado en el catalogo de identificaciones fiscales")
        
        if not re.fullmatch(tax_identification_obj.format, rfc.upper()):
            return False
        return True
