# from fastapi import Query
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.payments.payments import Payment
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.payments.payment_bank_deposit import PaymentBankDeposit
from domain.entities.filter import FilterBilling, UpdateCustomer
from sqlmodel import select
from datetime import datetime
from sqlalchemy import MetaData, Table

from sqlalchemy.dialects import postgresql

from domain.strategies.catalogs.cat_formapago_sat_strategy import (
    CatFormaPagoSATStrategy,
)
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

        print(self)

        self.session.session.add(payment)

    def link_customer(self, _filterupdate: UpdateCustomer):

        query = select(Payment).where(Payment.payment_id == _filterupdate["payment_id"])
        payment = self.session.session.exec(query).one()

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
        CatFormaPagoSATStrategy().apply(query_builder, payment_table)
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
                is_outer=True,
            )
            .add_join(
                subsidiaries_table,
                payment_table.subsidiary_id == subsidiaries_table.c.subsidiary_id,
                is_outer=True,
            )
            .add_join(
                companies_table,
                payment_table.company_id == companies_table.c.company_id,
                is_outer=True,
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

        compiled_stmt = query.compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )
        print(str(compiled_stmt))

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
        query = select(CatTaxes).where(CatTaxes.cat_tax_id == id)
        return self.session_manager.session.exec(query).one()
        pass
