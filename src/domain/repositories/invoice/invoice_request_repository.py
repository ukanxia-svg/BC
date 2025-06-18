from sqlmodel import Session, select
from datetime import datetime
from sqlmodel import update
from domain.entities.invoice.invoice_request import InvoiceRequestCustomer

class InvoiceRequestRepository:
    def __init__(self, session: Session):
        self.session = session

    def update_invoice_request_with_customer(self, invoice_request_id, customer: dict):
        customer_record = self.session.exec(
            select(InvoiceRequestCustomer).where(InvoiceRequestCustomer.invoice_request_id == invoice_request_id)
        ).first()

        if not customer_record:
            print(f" No se encontró un registro en InvoiceRequestCustomer con invoice_request_id={invoice_request_id}")
            return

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
                updated_at=datetime.utcnow()
            )
        )