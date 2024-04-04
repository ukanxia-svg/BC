# from fastapi import Query
from domain.entities.payments.payments import Payment, BankfeedPayment
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.payments.payment_bank_deposit import PaymentBankDeposit
from domain.entities.filter import FilterBilling, UpdateCustomer
from sqlmodel import select
from datetime import datetime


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

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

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

    def get_payment_list(self, filter_billing: FilterBilling):
        query = select(Payment)

        date_format = "%d/%m/%Y"
        filter_conditions = {
            "date_init": lambda val: (
                Payment.created_at >= datetime.strptime(val, date_format).date()
            ),
            "date_end": lambda val: (
                Payment.created_at <= datetime.strptime(val, date_format).date()
            ),
            "customer_id": lambda val: (Payment.customer_id == val),
            "reference_bankfeed": lambda val: (Payment.reference_bankfeed == val),
            "company_id": lambda val: (Payment.company_id == val),
        }

        for attr, condition in filter_conditions.items():
            attr_value = getattr(filter_billing, attr, None)
            if attr_value is not None:
                query = query.where(condition(attr_value))

        return self.session_manager.exec(query).all()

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
