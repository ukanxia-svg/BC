from sqlmodel import Session, and_, select, func
from datetime import datetime
from uuid_extensions import uuid7
from sqlmodel import update, text
from sqlalchemy.orm import selectinload
import pendulum
import re
from decimal import Decimal, ROUND_HALF_UP
from result import Err
from domain.utils.status_enums import StatusInvoiceRequest
from domain.utils.constants import TZ, FormatDate, FormatService, SCHEMA_BILLING, SEQ_INVOICE_REQUEST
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
from domain.entities.filter import FilterInvoiceRequest, FilterInvoiceSolicitude
from infrastructure.repositories.sequences.secuence_repository import SequenceRepository
import logging

logger = logging.getLogger(__name__)

class InvoiceRequestRepository:
    def __init__(self, session: Session):
        self.session = session

    def verify_customer_id(self, customer_id):
        customer_query = self.session.exec(
            select(InvoiceRequestCustomer).where(InvoiceRequestCustomer.customer_id == customer_id)
        ).first()
        return customer_query
    
    def verify_request_id(self, request_id):
        request_query = self.session.exec(
            select(InvoiceRequest).where(InvoiceRequest.request_id  == request_id)
        ).first()
        return request_query
    
    def verify_invoice_id(self, cfdi_id):
        invoice_query = self.session.exec(
            select(InvoiceRequest).where(InvoiceRequest.invoice_id == cfdi_id)
        ).first()
        if invoice_query:
            request_id = str(invoice_query.request_id)
            return request_id
        return None

    def get_invoice_request_pending(self, filters: FilterInvoiceRequest):
        query = (
            select(InvoiceRequest)
            .options(selectinload(InvoiceRequest.invoice_request_customer))
            .where(InvoiceRequest.process_type == FormatService.EXCHANGE.value,
                   InvoiceRequest.object_status_id == StatusInvoiceRequest.SOLICITADA.value)
        )
        total = self.session.exec(
            select(func.count()).select_from(query.subquery())
        ).one()
        if filters.page is not None and filters.max_rows is not None:
            offset = (filters.page - 1) * filters.max_rows
            query = query.offset(offset).limit(filters.max_rows)

        rows = self.session.exec(query).all()

        items = []
        for row in rows:
            row_dict = row.model_dump(mode="json")
            row_dict["invoice_request_customer"] = [
                customer.model_dump(mode="json")
                for customer in getattr(row, "invoice_request_customer", [])
            ]
            items.append(row_dict)
        return {
            "total": total,
            "items": items
        }
    
    def get_invoice_request(self, invoice_request_id):
        invoice_query = self.session.exec(
            select(InvoiceRequest).where(InvoiceRequest.invoice_request_id == invoice_request_id)
        ).first()
        customer_query = self.session.exec(
            select(InvoiceRequestCustomer).where(InvoiceRequestCustomer.invoice_request_id == invoice_query.invoice_request_id)
        ).first()
        if not invoice_query:
            return None
        return {
            "invoice_request": invoice_query.dict(),
            "invoice_customer": customer_query.dict() if customer_query else None
        }   
     
    def update_invoice_request_status(self, invoice_request_id: str, object_status_id: str):
        """
        Actualiza el campo object_status_id de InvoiceRequest.
        """
        invoice_request = self.session.exec(
            select(InvoiceRequest).where(InvoiceRequest.invoice_request_id == invoice_request_id)
        ).first()

        if not invoice_request:
            raise ValueError(f"No se encontró solicitud relacionada con id={invoice_request_id}")

        self.session.exec(
            update(InvoiceRequest)
            .where(InvoiceRequest.invoice_request_id == invoice_request_id)
            .values(object_status_id=object_status_id)
        )
        self.session.flush()
        return {"updated_fields": {"object_status_id": object_status_id}}

    def update_invoice_request_with_customer(self, invoice_request_id, customer: dict):
        now = pendulum.now(TZ)
        customer_record = self.session.exec(
            select(InvoiceRequestCustomer).where(InvoiceRequestCustomer.invoice_request_id == invoice_request_id)
        ).first()

        if not customer_record:
            return ValueError(f" No se encontró un registro en InvoiceRequestCustomer con invoice_request_id={invoice_request_id}")

        def get_field(key, default=""):
            val = customer.get(key, default)
            return val if val not in [None, ""] else default
        
        self.session.exec(
            update(InvoiceRequestCustomer)
            .where(InvoiceRequestCustomer.invoice_request_id == invoice_request_id)
            .values(
                usocfdi_sat=get_field("usocfdi_sat"),
                regimen_fiscal_value=get_field("regimen_fiscal"),
                short_name=get_field("short_name"),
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
        self.session.flush()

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
    def save_invoice_request_to_db(self, request, invoice, exist_customer,session_manager, context, company_name):
        now = pendulum.now(TZ)
        invoice_request_id = str(uuid7())
        invoice_id = str(uuid7())
        
        object_status_id = None
        process_type = request.get("process_type")
        if process_type == FormatService.EXCHANGE.value:
            object_status_id = StatusInvoiceRequest.SOLICITADA.value
            seq_repo = SequenceRepository()
            folio_request = seq_repo.get_nextval(SEQ_INVOICE_REQUEST)
        else:
            folio_request = None

        subtotal = Decimal("0.00")
        total_discount = Decimal("0.00")

        for detail in invoice.get("invoicedetail", []):
            quantity = Decimal(str(detail.get("quantity") or "0"))
            unit_price = Decimal(str(detail.get("unit_price") or "0"))
            discount = Decimal(str(detail.get("discount") or "0"))

            line_subtotal = (quantity * unit_price) - discount
            line_subtotal = line_subtotal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) 

            subtotal += line_subtotal
            total_discount += discount

        subtotal = subtotal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_discount = total_discount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        iva_rate = Decimal(str(invoice.get("iva_tax_number", "0")))
        if iva_rate > 1:
            iva_rate = iva_rate / Decimal("100")
        iva_amount = (subtotal - total_discount) * iva_rate
        iva_amount = iva_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        ieps_rate = Decimal(str(detail.get("ieps_tax_number", "0")))
        if ieps_rate > 1:
            ieps_rate = ieps_rate / Decimal("100")
        ieps_amount = (subtotal - total_discount) * ieps_rate
        ieps_amount = ieps_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        total = (subtotal - total_discount) + iva_amount + ieps_amount
        total = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Debug logging can be added here if needed for troubleshooting
        # logger.debug(f"Tax calculations - IVA rate: {iva_rate}, IEPS rate: {ieps_rate}")
        # logger.debug(f"Financial totals - Subtotal: {subtotal}, Total: {total}")

        invoice_request = InvoiceRequest(
            invoice_request_id=invoice_request_id,
            invoice_id=invoice_id,
            request_id=context.get("request_id"),
            subsidiary=request.get("subsidiary"),
            date_request=request.get("date_request"),
            process_type=process_type,
            iva_tax_number=iva_rate,
            cost_center = (invoice.get("cost_center") or "").strip(),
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
            subtotal=str(subtotal),
            total=str(total),
            discount=invoice.get("discount","0"),
            ticket_number=invoice.get("ticket_number",""),
            object_status_id=str(object_status_id) if object_status_id else None,
            folio_request=folio_request,
            company=company_name,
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
                quantity=str(detail.get("quantity")),
                unit_price=str(detail.get("unit_price")).strip(),
                discount=str(detail.get("discount", "0")).strip(),
                producto=detail.get("producto"),
                medida=detail.get("medida"),
                concept=detail.get("concept"),
                cost_center_id=detail.get("cost_center"),
                ieps_tax_number=ieps_rate,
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
            return Err(f"No se encontró {payment_invoice} relacionado en el catalogo")
        invoice_type_obj = self.session.exec(
            select(CatInvoicingTypes).where(
                CatInvoicingTypes.short_name == invoice_type,
            )
        ).first()
        if not invoice_type_obj:
            return Err(f"No se encontró {invoice_type} relacionado en el catalogo")
        invoice_subcat_obj = self.session.exec(
            select(CatInvoiceSubTypes).where(
                and_(
                    invoice_type_obj.cat_invoice_type_id == CatInvoiceSubTypes.cat_invoice_type_id,
                    CatInvoiceSubTypes.short_name == invoice_subcat
                )
            )
        ).first()
        if not invoice_subcat_obj:
            return Err(f"No se encontró {invoice_subcat} relacionado con {invoice_type}")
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
                return Err(f"No se encontró {operation_class} relacionado con {invoice_subcat}")

        return {
            "cat_payment_invoice_id": payment_inv.cat_payment_invoice_id,
            "cat_invoice_type_id": invoice_type_obj.cat_invoice_type_id,
            "cat_invoice_subcategory_id": invoice_subcat_obj.cat_invoice_subcategory_id,
            "cat_invoice_operation_class_id": operation_class_obj.cat_invoice_operation_class_id if operation_class else None,
            "is_correct": True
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