# from fastapi import Query
from domain.entities.payments.payments import Payment, BankfeedPayment
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.payments.payment_bank_deposit import PaymentBankDeposit
from domain.entities.filter import FilterBilling, UpdateCustomer
from sqlmodel import select
from datetime import datetime
from sqlalchemy import MetaData, Table
from sqlalchemy.dialects import postgresql

from domain.utils.constants import SCHEMA_BILLING


class BankfeedPaymentRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def payment_add(self, payment: BankfeedPayment):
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
        payment_table = self.create_table("payment")
        customers_table = self.create_table("customers")
        object_status_table = self.create_table("object_status")
        cat_status_table = self.create_table("cat_status")
        cat_banking_institution_table = self.create_table("cat_banking_institutions")
        subsidiaries_table = self.create_table("subsidiaries")
        companies_table = self.create_table("companies")

        query = (
            select(
                payment_table.c.created_by,
                payment_table.c.created_at,
                payment_table.c.updated_by,
                payment_table.c.updated_at,
                payment_table.c.payment_id,
                payment_table.c.customer_id,
                payment_table.c.subsidiary_id,
                payment_table.c.company_id,
                payment_table.c.total_amount,
                payment_table.c.subtotal_amount,
                payment_table.c.cat_tax_id,
                payment_table.c.tax_amount,
                payment_table.c.financial_expense,
                payment_table.c.serial_number,
                payment_table.c.description,
                payment_table.c.bank_account,
                payment_table.c.bank_link,
                payment_table.c.cat_formapago_sat_id,
                payment_table.c.cat_banking_institution_id,
                payment_table.c.cat_moneda_sat_id,
                payment_table.c.customers_reference_key,
                payment_table.c.reference_bankfeed,
                payment_table.c.object_status_id,
                cat_status_table.c.long_name.label("object_status_name"),
                cat_banking_institution_table.c.name.label("banking_institution_name"),
                customers_table.c.long_name.label("customer_name"),
                subsidiaries_table.c.name.label("subsidiary_name"),
                companies_table.c.name.label("company_name"),
            )
            .select_from(payment_table)
            .outerjoin(
                customers_table,
                payment_table.c.customer_id == customers_table.c.customer_id,
            )
            .join(
                object_status_table,
                payment_table.c.object_status_id
                == object_status_table.c.object_status_id,
            )
            .join(
                cat_status_table,
                object_status_table.c.cat_status_id == cat_status_table.c.cat_status_id,
            )
            .join(
                cat_banking_institution_table,
                payment_table.c.cat_banking_institution_id
                == cat_banking_institution_table.c.cat_banking_institution_id,
            )
            .join(
                subsidiaries_table,
                payment_table.c.subsidiary_id == subsidiaries_table.c.subsidiary_id,
            )
            .join(
                companies_table,
                payment_table.c.company_id == companies_table.c.company_id,
            )
        )

        if filter_billing.date_init:
            query = query.where(
                payment_table.c.created_at
                >= datetime.strptime(filter_billing.date_init, "%Y-%m-%d")
            )
        if filter_billing.date_end:
            query = query.where(
                payment_table.c.created_at
                <= datetime.strptime(filter_billing.date_end, "%Y-%m-%d")
            )
        if filter_billing.customer_id:
            query = query.where(
                payment_table.c.customer_id == filter_billing.customer_id
            )
        if filter_billing.reference_bankfeed:
            query = query.where(
                payment_table.c.reference_bankfeed == filter_billing.reference_bankfeed
            )
        if filter_billing.company_id:
            query = query.where(payment_table.c.company_id == filter_billing.company_id)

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
