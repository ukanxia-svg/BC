from sqlmodel import Session, select
from datetime import datetime
from uuid_extensions import uuid7
from uuid_extensions import uuid7
from sqlmodel import update
import pendulum
from domain.utils.constants import TZ, ErrorCodesAddress
from domain.entities.invoice.invoice_request import InvoiceRequestCustomer, InvoiceRequest, InvoiceRequestDetail, InvoiceRequestRelation
from domain.entities.catalogs.cat_countries import CatCountries
from domain.entities.catalogs.cat_states import CatStates
from domain.entities.catalogs.cat_cities import CatCities
from domain.entities.catalogs.cat_municipalities import CatMunicipalities
from domain.entities.catalogs.cat_zips import CatZips
from domain.entities.catalogs.cat_neighborhoods import CatNeighborhoods
class InvoiceRequestRepository:
    def __init__(self, session: Session):
        self.session = session

    def verify_customer_id(self, customer_id):
        customer_query = self.session.exec(
            select(InvoiceRequestCustomer).where(InvoiceRequestCustomer.customer_id == customer_id)
        ).first()
        return customer_query

    def verify_invoice_id(self, invoice_id):
        invoice_query = self.session.exec(
            select(InvoiceRequest).where(InvoiceRequest.invoice_id == invoice_id)
        ).first()
        return invoice_query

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

        self.session.exec(
            update(InvoiceRequestCustomer)
            .where(InvoiceRequestCustomer.invoice_request_id == invoice_request_id)
            .values(
                rfc=get_field("rfc"),
                usocfdi_sat=get_field("usocfdi_sat"),
                regimen_fiscal_value=get_field("regimen_fiscal_value"),
                short_name=get_field("short_name"),
                zip=get_field("zip"),
                cie_sap=get_field("cie_sap"),
                name=get_field("name"),
                street=get_field("street"),
                borough=get_field("neighborhood"),
                indoor_number=get_field("indoor_number"),
                outdoor_number=get_field("outdoor_number"),
                cp=get_field("cp"),
                country_sat_key=get_field("country_sat_key"),
                domicilio=get_field("domicilio"),
                country=get_field("country"),
                state=get_field("state"),
                locality=get_field("locality"),
                customer_name_id=get_field("customer_name_id"),
                customer_address_id=get_field("customer_address_id"),
                cat_regimenfiscal_sat_id=get_field("cat_regimenfiscal_sat_id"),
                customer_id=get_field("customer_id"),
                reference_key=get_field("reference_key"),
                customer_name=get_field("customer_name"),
                account_sap=get_field("account_sap"),
                associated_account=get_field("associated_account"),
                object_status_id=get_field("object_status_id"),
                subsidiary_id=get_field("subsidiary_id"),
                municipality=get_field("municipality"),
                city=get_field("city"),
                regimenfiscal_sat=get_field("regimenfiscal_sat"),
                neighborhood=get_field("neighborhood"),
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

    def get_address_customer_ids(self, country: str, state: str, zip: str, city: str, municipality: str, neighborhood: str):
        country_obj = self.session.exec(
            select(CatCountries).where(CatCountries.short_name == country)
        ).first()
        if not country_obj:
            raise ValueError(f"{ErrorCodesAddress.COUNTRY_ERROR}: {country}")

        state_obj = self.session.exec(
            select(CatStates).where(
                CatStates.cat_country_id == country_obj.cat_country_id,
                CatStates.short_name == state
            )
        ).first()
        if not state_obj:
            raise ValueError(f"{ErrorCodesAddress.STATE_ERROR}: {state} en país {country}")

        city_obj = self.session.exec(
            select(CatCities).where(
                CatCities.cat_state_id == state_obj.cat_state_id,
                CatCities.short_name == city
            )
        ).first()
        if not city_obj:
            raise ValueError(f"{ErrorCodesAddress.CITY_ERROR}: {city} en estado {state}")

        municipality_obj = self.session.exec(
            select(CatMunicipalities).where(
                CatMunicipalities.cat_city_id == city_obj.cat_city_id,
                CatMunicipalities.short_name == municipality,
            )
        ).first()  
        if not municipality_obj:
            raise ValueError(f"{ErrorCodesAddress.MUNICIPALITY_ERROR}: {municipality} en ciudad {city}")
        
        zip_obj = self.session.exec(
            select(CatZips).where(
                CatZips.zip_code == zip,
                CatZips.cat_municipality_id == municipality_obj.cat_municipality_id
            )
        ).first()
        if not zip_obj:
            raise ValueError(f"{ErrorCodesAddress.ZIP_ERROR}: {zip} en municipio {municipality}")

        neighborhood_obj = self.session.exec(
            select(CatNeighborhoods).where(
                CatNeighborhoods.cat_zip_id == zip_obj.cat_zip_id,
                CatNeighborhoods.short_name == neighborhood
            )
        ).first()
        if not neighborhood_obj:
            raise ValueError(f"Colonia no encontrada: {neighborhood} en ZIP {zip}")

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
                "id": municipality_obj.cat_municipality_id,
                "name": municipality_obj.name,
                "short_name": municipality_obj.short_name
            },
            "zip_code": {
                "id": zip_obj.cat_zip_id,
                "code": zip_obj.zip_code
            },
            "neighborhood": {
                "id": neighborhood_obj.cat_neighborhood_id,
                "name": neighborhood_obj.name,
                "short_name": neighborhood_obj.short_name
            },
        }
