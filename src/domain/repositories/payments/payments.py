# from fastapi import Query
from sqlmodel import select, func, text
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.payments.payments import Payment
from domain.entities.invoice.invoices import Invoices as Invoice
from domain.entities.companies.company import Company
from domain.entities.models import   PaymentInvoice
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.payments.payment_bank_deposit import PaymentBankDeposit
from domain.entities.filter import FilterBilling, UpdateCustomer
from datetime import datetime
from sqlalchemy import MetaData, Table
from domain.entities.filter import FilterPaymentInvoice
from domain.utils.requests import RequestRPaymentInvoice
import logging
from domain.utils.constants import DATE_NOW
from sqlalchemy import Boolean
from domain.utils.status_enums import  Facturas

# from sqlalchemy.dialects import postgresql

from domain.strategies.catalogs.cat_moneda_sat_strategy import CatMonedaSATStrategy
from domain.strategies.catalogs.cat_taxes_strategy import CatTaxesStrategy
from domain.strategies.catalogs.object_status_join_strategy import (
    CombinedStatusJoinStrategy,
)
from domain.utils.constants import SCHEMA_BILLING
from domain.utils.query_builder import QueryBuilder


class BankfeedPaymentRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def payment_add(self, payment):
        self.session_manager.session.add(payment)

    def payments_list(self, query, _filterbilling: FilterBilling):
        query_limit = query.offset(_filterbilling.page).limit(_filterbilling.max_rows)
        response = self.session_manager.session.exec(query_limit)
        return response.all()


class BankDepositRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def deposit_add(self, deposit: BankDeposit):
        self.session_manager.session.add(deposit)


class PaymentRepository:
    def create_table(self, table_name):
        return Table(
            table_name,
            self.metadata,
            autoload_with=self.session.bind,
            schema=SCHEMA_BILLING,
        )

    def __init__(self, session) -> None:
        self.session = session
        self.metadata = MetaData()

    def payment_add(self, payment: Payment):
        self.session_manager.session.add(payment)

    def link_customer(self, _filterupdate: UpdateCustomer):

        query = select(Payment).where(Payment.payment_id == _filterupdate["payment_id"])
        payment = self.session_manager.session.exec(query).one()

        payment.customer_id = None
        payment.subtotal_amount = None
        payment.cat_tax_id = None
        payment.tax_amount = None
        payment.financial_expense = None

        if _filterupdate.associate:
            payment.customer_id = _filterupdate.customer_id
            payment.subtotal_amount = _filterupdate.subtotal_amount
            payment.cat_tax_id = _filterupdate.tax_id
            payment.tax_amount = _filterupdate.tax_amount
            payment.financial_expense = _filterupdate.financial_expense

        self.session_manager.session.add(payment)
        self.session_manager.session.commit()

    def get_payment_list(self, filter_billing):
        payment_table = Payment

        customers_table = self.create_table("customers")
        cat_banking_institution_table = self.create_table("cat_banking_institutions")
        subsidiaries_table = self.create_table("subsidiaries")
        companies_table = self.create_table("companies")

        query_builder = QueryBuilder(payment_table)

        CombinedStatusJoinStrategy().apply(query_builder, payment_table)
        CatTaxesStrategy().apply(query_builder, payment_table)
        CatMonedaSATStrategy().apply(query_builder, payment_table)

        query_builder = (
            query_builder.add_join(
                customers_table,
                payment_table.customer_id == customers_table.c.customer_id,
                is_outer=True,
            )
            .add_join(
                cat_banking_institution_table,
                payment_table.cat_banking_institution_id
                == cat_banking_institution_table.c.cat_banking_institution_id,
            )
            .add_join(
                subsidiaries_table,
                payment_table.subsidiary_id == subsidiaries_table.c.subsidiary_id,
            )
            .add_join(
                companies_table,
                payment_table.company_id == companies_table.c.company_id,
            )
        )

        if filter_billing.date_init:
            query_builder = query_builder.add_condition(
                payment_table.created_at
                >= datetime.strptime(filter_billing.date_init, "%d/%m/%Y")
            )
        if filter_billing.date_end:
            query_builder = query_builder.add_condition(
                payment_table.created_at
                <= datetime.strptime(filter_billing.date_end, "%d/%m/%Y")
            )
        if filter_billing.customer_id:
            query_builder = query_builder.add_condition(
                payment_table.customer_id == filter_billing.customer_id
            )
        if filter_billing.reference_bankfeed:
            query_builder = query_builder.add_condition(
                payment_table.reference_bankfeed == filter_billing.reference_bankfeed
            )
        if filter_billing.company_id:
            query_builder = query_builder.add_condition(
                payment_table.company_id == filter_billing.company_id
            )

        query_builder.add_select_columns(
            Payment.payment_id,
            Payment.customer_id,
            customers_table.c.name.label("customer_name"),
            Payment.subsidiary_id,
            subsidiaries_table.c.name.label("subsidiary_name"),
            Payment.company_id,
            companies_table.c.name.label("company_name"),
            Payment.payment_date,
            Payment.total_amount,
            Payment.subtotal_amount,
            Payment.cat_tax_id,
            CatTaxes.name.label("cat_tax_name"),
            Payment.tax_amount,
            Payment.financial_expense,
            Payment.serial_number,
            Payment.description,
            Payment.bank_account,
            Payment.bank_link,
            Payment.cat_formapago_sat_id,
            CatFormaPagoSat.long_name.label("cat_formapago_sat_name"),
            Payment.cat_banking_institution_id,
            cat_banking_institution_table.c.name.label("cat_banking_institution_name"),
            Payment.cat_moneda_sat_id,
            CatMonedaSat.long_name.label("cat_moneda_sat_name"),
            Payment.customers_reference_key,
            Payment.reference_bankfeed,
            Payment.object_status_id,
            CatStatus.name.label("object_status_name"),
        )
        query = query_builder.build()

        # compiled_stmt = query.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})
        # print(str(compiled_stmt))

        results = self.session.execute(query).mappings().all()

        return results

    def get_payment_id(self, id: str):
        query = select(Payment).where(Payment.payment_id == id)
        return self.session_manager.session.exec(query).one()


class PaymentBankDepositRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def payment_bank_add(self, payment: PaymentBankDeposit):
        self.session_manager.session.add(payment)

    def payment_bank_delete(self, paymentId):
        query = select(PaymentBankDeposit).where(
            PaymentBankDeposit.payment_bank_deposit_id == paymentId
        )
        paymentBankDeposit = self.session_manager.session.exec(query).one()
        self.session_manager.session.delete(paymentBankDeposit)
        self.session_manager.session.commit()


class CatBankingInstitutionRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def get_banking_institution_id(self, name: str):
        query = select(CatBankingInstitution).where(
            CatBankingInstitution.short_name == name
        )
        return self.session_manager.session.exec(query).one()


class CatTaxesRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def get_cat_taxes(self, id: str):
        return self.session_manager.session.exec(Query).one()



class RelationshipPaymentInvoice:
    def __init__(self, session_manager)->None:
        self.session_manager= session_manager
        self.logger = logging.getLogger(__name__)

    
    
    def get_payments_invoices_list(self, _filterpaymentinvoice: FilterPaymentInvoice):
        

        
        UUID_PENDING_PAY_STATUS= Facturas.PENDIENTE_DE_PAGO.value
        
        FILTER_STATUS_PAYMENTS_INVOICES = [UUID_PENDING_PAY_STATUS]
        
        

        with self.session_manager.session as session:
        
            stmt_amount_related_invoice = (
                select(
                    PaymentInvoice.invoice_id,
                func.sum(PaymentInvoice.amount_related).label("amount_related")
                ).group_by(PaymentInvoice.invoice_id).subquery()
            )
            
            stmt_invoices = select(Invoice.invoice_id,
                            Invoice.folio,
                            Invoice.subtotal,
                            Invoice.total,
                            Invoice.observations,
                            Invoice.exchange_rate,
                            Invoice.customer_id,
                            Invoice.object_status_id,
                            CatMonedaSat.c_moneda,
                            Company.company_id,
                            Company.name.label("company_name"),
                            CatTaxes.tax_percentage,
                            CatTaxes.cat_tax_id.label("tax_id"),
                            stmt_amount_related_invoice.c.amount_related,
                            CatStatus.name.label("invoice_status"),
                                )\
                                .select_from(Invoice)\
                                .join(Company, Invoice.company_id==Company.company_id, isouter=True)\
                                .join(CatTaxes, Invoice.iva_cat_taxes_id==CatTaxes.cat_tax_id, isouter=True)\
                                .join(ObjectStatus, Invoice.object_status_id==ObjectStatus.object_status_id, isouter=True)\
                                .join(CatMonedaSat, Invoice.cat_moneda_sat_id==CatMonedaSat.cat_moneda_sat_id, isouter=True)\
                                .join(stmt_amount_related_invoice,Invoice.invoice_id == stmt_amount_related_invoice.c.invoice_id, isouter=True)
                                
            
            stmt_invoices = stmt_invoices.join(CatStatus, ObjectStatus.cat_status_id==CatStatus.cat_status_id)   
            stmt_invoices =stmt_invoices.where(Invoice.object_status_id.in_(FILTER_STATUS_PAYMENTS_INVOICES))


            stmt_amount_related_payment = (
                select(
                    PaymentInvoice.payment_id,
                func.sum(PaymentInvoice.amount_related).label("amount_related")
                ).group_by(PaymentInvoice.payment_id).subquery()
            )
            
            
            stmt_payments = select(Payment.payment_id,
                                Payment.total_amount,
                                Payment.subtotal_amount,
                                Payment.financial_expense,
                                Payment.reference_bankfeed,
                                Payment.company_id,
                                Payment.payment_date,
                                Payment.customer_id,
                                Payment.object_status_id,
                                CatStatus.name,
                                CatMonedaSat.cat_moneda_sat_id,
                                CatMonedaSat.c_moneda,
                                CatTaxes.tax_percentage,
                                CatTaxes.cat_tax_id.label("tax_id"),
                                stmt_amount_related_payment.c.amount_related,
                                CatStatus.name.label("payment_status"),

                                )\
                                .select_from(Payment)\
                                .join(ObjectStatus, Payment.object_status_id==ObjectStatus.object_status_id, isouter=True)\
                                .join(CatMonedaSat, Payment.cat_moneda_sat_id==CatMonedaSat.cat_moneda_sat_id, isouter=True)\
                                .join(CatTaxes, Payment.cat_tax_id==CatTaxes.cat_tax_id, isouter=True)\
                                .join(stmt_amount_related_payment,Payment.payment_id==stmt_amount_related_payment.c.payment_id, isouter=True)
                                        
                                        
            stmt_payments = stmt_payments.join(CatStatus, ObjectStatus.cat_status_id==CatStatus.cat_status_id)   
            stmt_payments = stmt_payments.where(Payment.object_status_id.in_(FILTER_STATUS_PAYMENTS_INVOICES))
                        

            if _filterpaymentinvoice.date_init != None and _filterpaymentinvoice.date_end !=None :
                
                oldformat =  "%d/%m/%Y"
                d_start = datetime.strptime(_filterpaymentinvoice.date_init, oldformat)
                starting =  d_start.strftime("%Y-%m-%d")
                starting =f"{starting} 00:00:00"
                
                d_end = datetime.strptime(_filterpaymentinvoice.date_end, oldformat)
                ending =  d_end.strftime("%Y-%m-%d")
                ending =f"{ending} 23:59:59"
                
                
                stmt_invoices =stmt_invoices.filter(text("invoices.created_at at time zone 'utc' at time zone 'Mexico/General'  between :starting and :ending")).params(starting = starting, ending = ending)
                stmt_payments =stmt_payments.filter(text("payment.created_at at time zone 'utc' at time zone 'Mexico/General'  between :starting and :ending")).params(starting = starting, ending = ending)
            
            
            
            if _filterpaymentinvoice.company_id != None:
                stmt_invoices =stmt_invoices.where(Invoice.company_id ==_filterpaymentinvoice.company_id)
                stmt_payments =stmt_payments.where(Payment.company_id ==_filterpaymentinvoice.company_id)
                
            if _filterpaymentinvoice.customer_id != None:
                stmt_invoices =stmt_invoices.where(Invoice.customer_id ==_filterpaymentinvoice.customer_id)
                stmt_payments =stmt_payments.where(Payment.customer_id ==_filterpaymentinvoice.customer_id)
                

            
            invoices = session.execute(stmt_invoices).all()
            payments = session.execute(stmt_payments).all()
            
            
        
    
            return payments, invoices
        
    def create_relationship_payment_invoice(self, payment_invoice_row:dict):
  
        try:
    
            with self.session_manager.session as session:
                
                invoice_row = PaymentInvoice(**payment_invoice_row)

                session.add(invoice_row)
                session.commit()
            
        except Exception as e:
            self.logger.error(e)

            
                    
    def update_invoice_status(self, invoice_id: str, created_by:str,invoice_amount_available:Boolean):
        
        try:
  
            with self.session_manager.session as session:
                
                stmt_invoice = select(Invoice).where(Invoice.invoice_id == invoice_id)
                result =  session.exec(stmt_invoice)
                invoice_model =result.one()

                invoice_model.updated_by = created_by
                invoice_model.updated_at = DATE_NOW
                
                if  not invoice_amount_available:
                    
                    
                    uuid_payed = Facturas.PAGADA_TEST.value#PAGADO

                    invoice_model.object_status_id = uuid_payed
                    
                    
                else:
                    
                    uuid_pending = Facturas.PENDIENTE_DE_PAGO.value #PENDIENTE DE PAGO

                    invoice_model.object_status_id = uuid_pending
                                

                session.add(invoice_model)
                session.commit()
        except Exception as e:
            self.logger.error(e)
            
    def update_payment_status(self, payment_id: str, created_by:str,payment_amount_available:Boolean):
        
        try:
  
            with self.session_manager.session as session:
                
                stmt_invoice = select(Payment).where(Payment.payment_id == payment_id)
                result =  session.exec(stmt_invoice)
                payment_model =result.one()

                payment_model.updated_by = created_by
                payment_model.updated_at = DATE_NOW
                
                if  not payment_amount_available:
                    
                    
                    uuid_payed = Facturas.PAGADA_TEST.value#PAGADO

                    payment_model.object_status_id = uuid_payed
                    
                    
                else:
                    
                    uuid_pending = Facturas.PENDIENTE_DE_PAGO.value #PENDIENTE DE PAGO

                    payment_model.object_status_id=uuid_pending
                                

                session.add(payment_model)
                session.commit()
        except Exception as e:
            self.logger.error(e)
        
                 
    def update_payment_invoice_amount(self,payment_invoice_model:PaymentInvoice, amount_to_relate, created_by:str):
        
        try:
            with self.session_manager.session as session:
                
                payment_invoice_model.amount_related = float(payment_invoice_model.amount_related) + float(amount_to_relate)
                payment_invoice_model.updated_by = created_by
                payment_invoice_model.updated_at = DATE_NOW
                
                session.add(payment_invoice_model)
                session.commit()  
        except Exception as e:
            self.logger.error(e)
                
    def update_only_payment(self, data:RequestRPaymentInvoice):
        
        payment_amount_available, _=self.verify_available_payment(data.payments_list[0].payment_id)
        try:
            
            with self.session_manager.session as session:


                stmt_payment = select(Payment).where(Payment.payment_id == data.payments_list[0].payment_id)
                result = session.exec(stmt_payment)
                payment_model =result.one()
                
                if payment_amount_available:
                        
                    uuid_pending = Facturas.PENDIENTE_DE_PAGO.value #PENDIENTE DE PAGO
                    
                    payment_model.object_status_id = uuid_pending
                    payment_model.updated_by = data.created_by
                    payment_model.updated_at = DATE_NOW

                    

                else :

                    uuid_payed = Facturas.PAGADA_TEST.value#PAGADO

                    payment_model.object_status_id = uuid_payed
                    payment_model.updated_by = data.created_by
                    payment_model.updated_at = DATE_NOW

            

                    
                session.add(payment_model)
                session.commit()
                
        except Exception as e:
            self.logger.error(e)

    def update_only_invoice(self, data:RequestRPaymentInvoice):
        
        invoice_amount_available, _ =self.verify_available_invoice(data.invoices_list[0].invoice_id)

        try:
            
            with self.session_manager.session as session:
            
                stmt_invoice = select(Invoice).where(Invoice.invoice_id == data.invoices_list[0].invoice_id)
                result = session.exec(stmt_invoice)
                invoice_model =result.one()
                
                invoice_model.updated_by = data.created_by
                invoice_model.updated_at = DATE_NOW
                
                if invoice_amount_available:
                        
                    uuid_pending = Facturas.PENDIENTE_DE_PAGO.value #PENDIENTE DE PAGO
                    
                    invoice_model.object_status_id = uuid_pending

                    
                else :

                    uuid_payed = Facturas.PAGADA_TEST.value#PAGADO

                    invoice_model.object_status_id = uuid_payed

            

                    
                session.add(invoice_model)
                session.commit()
                
        except Exception as e:
            self.logger.error(e)
            
    def verify_available_invoice(self,invoice_id:str):
        
        stmt_amount_related_invoices = (
        select(
                PaymentInvoice.invoice_id,
            func.sum(PaymentInvoice.amount_related).label("amount_related")
            ).group_by(PaymentInvoice.invoice_id).subquery()
        )
        
        stmt =  select(Invoice.invoice_id,
                        Invoice.subtotal,
                        stmt_amount_related_invoices.c.amount_related)\
                        .join(stmt_amount_related_invoices,Invoice.invoice_id==stmt_amount_related_invoices.c.invoice_id, isouter=True)
        with self.session_manager.session as session:
            stmt = stmt.where(Invoice.invoice_id==invoice_id)
            
            result = session.exec(stmt).first()
            if not result:
                raise   Exception(f"Error: Payment ID {invoice_id} not found")
            
            invoice_id,subtotal_invoice ,amount_total_invoice =result
            subtotal_invoice=float(subtotal_invoice)
            
            amount_total_invoice = 0 if amount_total_invoice is None else amount_total_invoice
            
            amount_to_relate = subtotal_invoice - amount_total_invoice
            
            invoice_amount_available = False if amount_total_invoice  >=  subtotal_invoice else True
                
                
            
            return invoice_amount_available, amount_to_relate

    def verify_available_payment(self,payment_id:str):
    
        stmt_amount_related_payments = (
        select(
                PaymentInvoice.payment_id,
            func.sum(PaymentInvoice.amount_related).label("amount_related")
            ).group_by(PaymentInvoice.payment_id).subquery()
        )
        
        stmt =  select(Payment.payment_id,
                        Payment.subtotal_amount,
                        stmt_amount_related_payments.c.amount_related
                        )\
            .join(stmt_amount_related_payments,Payment.payment_id==stmt_amount_related_payments.c.payment_id, isouter=True)
                        
        stmt = stmt.where(Payment.payment_id==payment_id)
        with self.session_manager.session as session:
        
            result = session.exec(stmt).first()
            
            if not result:
             raise   Exception(f"Error: Invoice ID {payment_id} not found")
            
            payment_id,subtotal_payment ,amount_total_payment = result
            subtotal_payment=float(subtotal_payment)
            
            
            amount_total_payment = 0 if amount_total_payment is None else amount_total_payment
            
            amount_to_relate_payment = subtotal_payment - amount_total_payment
            
            payment_amount_available =  False if amount_total_payment  >=  subtotal_payment else True
                    
                    
                
            return payment_amount_available, amount_to_relate_payment

    def get_relationship_payment_invoice(self,invoice_id:str, payment_id:str ):
        
        with self.session_manager.session as session:
            stmt_verify_exist_relationship = select(PaymentInvoice)\
                                                .where(PaymentInvoice.invoice_id==invoice_id)\
                                                .where(PaymentInvoice.payment_id==payment_id)

            result = session.exec(stmt_verify_exist_relationship)
            
            return result.first()
        
    def verify_incoming_amount(self, incoming_amount:str, amount_to_relate_invoice:str, amount_to_relate_payment:str ):
        
        amount_incomning_is_superior_invoice = True if float(incoming_amount) <= float(amount_to_relate_invoice) else False
        amount_incomning_is_superior_payment = True if float(incoming_amount) <= float(amount_to_relate_payment) else False
        
        return amount_incomning_is_superior_invoice, amount_incomning_is_superior_payment