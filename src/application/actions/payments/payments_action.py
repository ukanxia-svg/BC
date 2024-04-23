import json
from result import Ok, Err
from domain.utils.constants import ErrorCode
from collections import namedtuple

from uuid_extensions import uuid7
from decimal import Decimal

from domain.entities.payments.payments import Payment
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.payments.payment_bank_deposit import PaymentBankDeposit

from infrastructure.session_manager import SessionManager
from domain.repositories.payments.payments import (
    BankDepositRepository,
    PaymentRepository,
    CatBankingInstitutionRepository,
    PaymentBankDepositRepository,
    CatTaxesRepository,
)
from datetime import datetime
from domain.entities.filter import FilterBilling, UpdateCustomer
from domain.utils.replace_to_str import replace, replace_to_str
from application.actions.custom_action import register_action
from infrastructure.session_transaction import session_transaction


def payment_bank_deposit_create_in(information):
    data = information

    with SessionManager() as session_manager:

        institution = CatBankingInstitutionRepository(
            session_manager
        ).get_banking_institution_id(data["Banco"])
        if institution == None:
            return Err(ErrorCode.NOT_VALID_BANK)

        bank_deposit_data = {
            "bank_deposit_id": uuid7(),
            "bankfeed_payment_id": "adlasdl211231-1231230",
            "cat_banking_institution_id": institution.cat_banking_institution_id,
            "subsidiary_id": "d9a17510-6e58-49f4-a7b4-31a6c7ba15c6",
            "concept": data.get("Concepto"),
            "bank_account": data.get("Cuenta bancaria"),
            "bank_link": data.get("Cuenta puente"),
            "bank_deposit_date": data.get("Fecha pago"),
            "serial_number": data.get("serial_number"),
            "cat_formapago_sat_id": "f7e34e67-4f6d-45ca-90c6-ea80c0 a33810",
            "total_amount": data.get("Importe"),
            "cat_moneda_sat_id": "17e2b120-9cbc-4ba5-ab6c-31b93e556a16",
            "reference_bankfeed": "17e2d125-95bc-4bb5-ab6c-31b93e556a16",
            "exchange_type": 200,
            "customers_reference_key": None,
            "object_status_id": "asdasdasd-asd-asd123-asd123",
            "user_create": "DS-BILLING",
            "create_date": datetime.now(),
            "enterprise_id": "asdasdasd-asd-asd123-asd123",
        }
        data_bank_deposit = BankDeposit(**bank_deposit_data)

        payment_data = {
            "payment_id": uuid7(),
            "customer_id": None,
            "subsidiary_id": bank_deposit_data.get("subsidiary_id"),
            "total_amount": bank_deposit_data.get("total_amount"),
            "subtotal_amount": None,
            "iva": None,
            "iva_amount": 0,
            "bank_account": bank_deposit_data["bank_account"],
            "bank_link": bank_deposit_data.get("bank_link"),
            "cat_formatopago_sat_id": bank_deposit_data["cat_formapago_sat_id"],
            "cat_institutions_id": bank_deposit_data["cat_institutions_id"],
            "cat_moneda_sat_id": bank_deposit_data[""],
            "customers_reference_key": None,
            "reference_bankfeed": None,
            "object_status_id": "17e2b120-9cbc-4ba5-ab6c-31b93e556a16",
            "user_create": "DS-BILLING",
            "create_date": datetime.now(),
            "user_update": "DS-BILLING",
            "update_date": datetime.now(),
        }
        data_payment = Payment(**payment_data)

        payment_bank_deposit_data = {
            "payment_bank_deposit_id": uuid7(),
            "payment_id": payment_data.get("payment_id"),
            "bank_deposit_id": bank_deposit_data.get("bank_deposit_id"),
            "object_status_id": "17e2b120-9cbc-4ba5-ab6c-31b93e556a16",
            "user_create": "DS-BILLING",
            "create_date": datetime.now(),
            "user_update": "DS-BILLING",
            "update_date": datetime.now(),
        }
        data_payment_bank_deposit = PaymentBankDeposit(**payment_bank_deposit_data)

        bank_deposit_repository = BankDepositRepository(session_manager)
        bank_deposit_repository.deposit_add(data_bank_deposit)

        payment_repository = PaymentRepository(session_manager)
        payment_repository.payment_add(data_payment)

        payment_bank_deposit_repository = PaymentBankDepositRepository(session_manager)
        payment_bank_deposit_repository.payment_bank_add(data_payment_bank_deposit)

    return Ok("payment created successfully")


def payment_bank_payment_create_in(information):
    information["payment_id"] = uuid7()
    information["user_create"] = "DS-BILLING"
    information["create_date"] = datetime.now()

    dataPayment = Payment(**information)

    with SessionManager() as session_manager:
        payment_repository = PaymentRepository(session_manager)
        payment_repository.payment_add(dataPayment)

    return Ok("Payment created")


def associate_payment_in(information):
    with SessionManager() as session_manager:
        bank_deposit_repository = PaymentBankDepositRepository(session_manager)

        # 1 - add
        # 0 - delete
        if information["action_id"] == "1":
            information["payment_bank_deposit_id"] = uuid7()
            information["user_create"] = "DS-BILLING"
            information["create_date"] = datetime.now()

            dataBankDeposit = PaymentBankDeposit(**information)

            bank_deposit_repository.payment_bank_add(dataBankDeposit)
        else:
            if information.get("payment_bank_deposit_id"):
                bank_deposit_repository.payment_bank_delete(
                    information["payment_bank_deposit_id"]
                )

    return Ok("Payment associated")


@register_action("billing-collect-payment-customer-add-in")
def associate_customer_in(information, context):
    filters = UpdateCustomer(**information)
    with SessionManager() as session_manager:
        payment_repository = PaymentRepository(session_manager)

        payment = payment_repository.get_payment_id(filters.payment_id)

        data = {
            "associate": filters.associate,
            "payment_id": filters.payment_id,
        }

        if filters.associate:
            tax = CatTaxesRepository(session_manager).get_cat_taxes(filters.cat_tax_id)
            tax_amount = payment.total_amount * tax.tax_number
            subtotal_amount = payment.total_amount - tax_amount
            data = {
                "associate": filters.associate,
                "payment_id": filters.payment_id,
                "tax_id": filters.cat_tax_id,
                "tax_amount": tax_amount,
                "subtotal_amount": subtotal_amount,
                "customer_id": filters.customer_id,
                "financial_expense": filters.financial_expense,
            }

        payment_repository.link_customer(data)

    return Ok("Payment Associated")


def get_cat_banking_institution(information):
    institution: CatBankingInstitution
    with SessionManager() as session_manager:
        institution = CatBankingInstitutionRepository(
            session_manager
        ).get_banking_institution_id(information)
        if institution == None:
            return Err(ErrorCode.NOT_VALID_BANK.value)
        else:
            return Ok(institution.model_dump())


@register_action("billing-collect-payment-create-in")
def payment_create_in(information, context):
    with SessionManager() as session_manager:
        data_payment = Payment(**information)
        tax = CatTaxesRepository(session_manager).get_cat_taxes(data_payment.cat_tax_id)
        tax_amount = data_payment.total_amount * tax.tax_number
        data_payment.subtotal_amount = data_payment.total_amount - tax_amount
        data_payment.object_status_id = "018e7740-3ab0-7aa1-bc44-9dd40d59ff02"
        data_payment.subsidiary_id = "018e7738-c6c4-7733-88e0-c757473d2380"
        payment_repository = PaymentRepository(session_manager)
        payment_repository.payment_add(data_payment)

        return Ok("Payment created")


@register_action("billing-collect-payment-list-in")
@session_transaction
def get_payment_list(filters, context):
    try:
        session = context.get("session")
        filters_billing = FilterBilling(**filters)

        payments = PaymentRepository(session).get_payment_list(filters_billing)

        if not payments:
            return Err(ErrorCode.WITHOUT_INFORMATION.value)

        formatted_results = [replace_to_str(result) for result in payments]

        return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
