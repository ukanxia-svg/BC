import datetime
from decimal import Decimal, InvalidOperation
import logging
from typing import Optional

import pendulum
from result import Err, Ok
from application.events_manager import DOMAIN_EVENTS
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.repositories.customer.customer_integration import CustomerIntegrationRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.payments.payments import BankDepositRepository, PaymentRepository
from domain.utils.constants import TZ, Subsidiaries
from domain.utils.replace_to_str import replace_to_str
from domain.utils.response_message import ErrorMessage
from domain.utils.status_enums import FormaPago, Pagos, PagosCopan
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)
_DATE_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d")

def _init_repositories(sm):
    return (
        CatTaxesRepository(CatTaxes, sm.session),  
        PaymentRepository(sm.session), 
        BankDepositRepository(sm),
        CustomerIntegrationRepository(sm),
        CustomerRepository(sm),
    )

def _validate_customers(payments_data, customer_repo):
    customer_ids = [p.get("customer_id") for p in payments_data if p.get("customer_id")]
    if len(customer_ids) > 1:
        rfc_validation = validate_customer_with_rfc(customer_ids, customer_repo)
        logger.debug(f"rfc_validation: {rfc_validation}")
        return not isinstance(rfc_validation, Err)
    return True


def _get_bank_deposit(payments_data, payment_repository, bank_deposit_repository):
    first_payment_info = payments_data[0]
    payment_id = first_payment_info.get("payment_id")
    bank_deposit_id = payment_repository.get_validate_bank_deposit(payment_id)
    bank_deposit = bank_deposit_repository.get_payment_id(bank_deposit_id)
    bank_deposit.object_status_id = PagosCopan.ASOCIADO.value
    return bank_deposit, bank_deposit_id


def _assign_customer_integration(payments_data, bank_deposit, customer_int_repository):
    if len(payments_data) == 1 and payments_data[0].get("customer_integration_id"):
        integration_id = payments_data[0]["customer_integration_id"]
        bank_deposit.customer_integration_id = integration_id
        customer_integration = customer_int_repository.get_customer_integration_by_id(integration_id)
        if customer_integration:
            bank_deposit.customer_id = customer_integration.customer_id


def _process_payments(payments_data, tax_repository, bank_deposit_id, context, customer_int_repository):
    payments_dicts, update = [], {}
    for idx, payment_info in enumerate(payments_data):
        if idx > 0 and "total_amount" in payment_info and payment_info["total_amount"] is not None:
            payment_info["balance"] = payment_info["total_amount"]

        if _is_cancelled_payment(payment_info):
            update[payment_info["payment_id"]] = {"object_status_id": Pagos.CANCELADO_COPAN.value}
            continue

        if payment_info.get("customer_integration_id"):
            customer_integration = customer_int_repository.get_customer_integration_by_id(
                payment_info["customer_integration_id"]
            )
            if customer_integration:
                payment_info["customer_id"] = customer_integration.customer_id

        subtotal, tax_amount = _calculate_taxes(payment_info, tax_repository)
        payment_dict = _build_payment_dict(payment_info, bank_deposit_id, subtotal, tax_amount, context)
        payments_dicts.append(payment_dict)

    return payments_dicts, update

def _is_cancelled_payment(payment_info):
    return "payment_id" in payment_info and len(payment_info) == 1

def _calculate_taxes(payment_info, tax_repository):
    tax = tax_repository.get_cat_taxes(payment_info.get("cat_tax_id"))
    tax_number = Decimal(tax.tax_number or 0)

    if tax_number == 0:
        logger.warning(f"Tax number is 0 for cat_tax_id={payment_info.get('cat_tax_id')}, assigning subtotal=total and tax=0")
        subtotal = Decimal(payment_info["total_amount"])
        tax_amount = Decimal(0)
    else:
        subtotal = Decimal(payment_info["total_amount"]) / (1 + tax_number)
        tax_amount = Decimal(payment_info["total_amount"]) - subtotal

    subtotal = round(subtotal, 2)
    tax_amount = round(tax_amount, 2)
    return subtotal, tax_amount

def _build_payment_dict(payment_info, bank_deposit_id, subtotal, tax_amount, context):
    payment_dict = payment_info.copy()
    payment_dict.update(
        {
            "bank_deposit_id": bank_deposit_id,
            "subtotal_amount": subtotal,
            "tax_amount": tax_amount,
            "subsidiary_id": Subsidiaries.NACIONAL.value,
            "object_status_id": Pagos.SIN_APLICAR_COPAN.value,
            "created_by": context["email"],
            "cat_formapago_sat_id": payment_info.get("cat_formapago_sat_id", FormaPago.POR_DEFINIR.value),
        }
    )
    return payment_dict


def _update_or_insert_payments(payments_data, payments_dicts, payment_repository, update):
    if len(payments_data) == 1 and len(payments_data[0]) != 1:
        payment_dict = payments_dicts[0]
        payment_result = payment_repository.get_payment_id(payment_dict.get("payment_id"))
        if not payment_result:
            return Err(ErrorMessage.PAYMENT_NO_FOUND.value)
        for field, value in payment_dict.items():
            setattr(payment_result, field, value)
        payment_result.updated_at = pendulum.now(TZ)
        payment_repository.update_payment(payment_result)
    else:
        payment_repository.bulk_insert_partials(payments_dicts)

    payment_repository.update_payment_object_status(update)

def _publish_domain_events(context, payments_dicts, bank_deposit_id):
    try:
        with SessionManager() as session_manager:
            payment_repository = PaymentRepository(session_manager.session)
            bank_deposit_repository = BankDepositRepository(session_manager)

            payments = [
                fill_domain_payment(payment_repository.get_payment_id(item["payment_id"]))
                for item in payments_dicts
            ]
            bank_deposit_result = fill_domain_bank_deposit(
                bank_deposit_repository.get_payment_id(bank_deposit_id)
            )

            data_domain = {"payment": payments, "bank_deposit": bank_deposit_result}
            DOMAIN_EVENTS[context["event"]][0]["data"] = data_domain
            return Ok("Partial created")
    except Exception as e:
        logger.error(f"partial_payment_create_in: {e}")
        return Err(ErrorMessage.PAYMENT_NO_FOUND.value)
    
def fill_domain_payment(data):
    try:
        logger.debug(f"fill_domain_payment: {data}")

        result_data = {
            "payment_id": data.payment_id,
            "customer_id": data.customer_id,
            "subsidiary_id": data.subsidiary_id,
            "company_id": data.company_id,
            "payment_date": data.payment_date,
            "total_amount": data.total_amount,
            "subtotal_amount": data.subtotal_amount,
            "cat_tax_id": data.cat_tax_id,
            "tax_amount": data.tax_amount,
            "financial_expense": data.financial_expense,
            "serial_number": data.serial_number,
            "description": data.description,
            "bank_account": data.bank_account,
            "bank_link": data.bank_link,
            "cat_formapago_sat_id": data.cat_formapago_sat_id,
            "cat_banking_institution_id": data.cat_banking_institution_id,
            "cat_moneda_sat_id": data.cat_moneda_sat_id,
            "customers_reference_key": data.customers_reference_key,
            "reference_bankfeed": data.reference_bankfeed,
            "object_status_id": data.object_status_id,
            "retention": data.retention,
            "financial_expense_apply": data.financial_expense_apply,
            "bank_deposit_id": data.bank_deposit_id,
            "cat_concept_payment_id": data.cat_concept_payment_id,
            "customer_integration_id": data.customer_integration_id,
        }

        return replace_to_str(result_data)

    except Exception as e:
        logger.error(f"fill_domain_payment: {e}")
        raise e
    
def fill_domain_bank_deposit(data):
    try:
        logger.debug(f"fill_domain_bank_deposit: {data}")

        result_data = {
            "bank_deposit_id": data.bank_deposit_id,
            "bankfeed_payment_id": data.bankfeed_payment_id,
            "cat_banking_institution_id": data.cat_banking_institution_id,
            "customer_id": data.customer_id,
            "subsidiary_id": data.subsidiary_id,
            "company_id": data.company_id,
            "concept": data.concept,
            "bank_account": data.bank_account,
            "bank_link": data.bank_link,
            "bank_deposit_date": data.bank_deposit_date,
            "serial_number": data.serial_number,
            "cat_formapago_sat_id": data.cat_formapago_sat_id,
            "total_amount": data.total_amount,
            "cat_moneda_sat_id": data.cat_moneda_sat_id,
            "reference_bankfeed": data.reference_bankfeed,
            "exchange_type": data.exchange_type,
            "customers_reference_key": data.customers_reference_key,
            "object_status_id": data.object_status_id,
            "operation_number": data.operation_number,
            "banco_emisor": data.banco_emisor,
            "rfc_emisor": data.rfc_emisor,
            "banco_receptor": data.banco_receptor,
            "rfc_receptor": data.rfc_receptor,
            "banco_ordenante": data.banco_ordenante,
            "rfc_ordenante": data.rfc_ordenante,
            "created_by": data.created_by,
            "created_at": data.created_at,
            "updated_by": data.updated_by,
            "updated_at": data.updated_at,
            "customer_integration_id": data.customer_integration_id,
        }

        return replace_to_str(result_data)

    except Exception as e:
        logger.error(f"fill_domain_bank_deposit: {e}")
        raise e
    
def validate_customer_with_rfc(customer_ids, customer_repo):
    rfc_list = customer_repo.get_customers_with_rfc(customer_ids)

    all_rfcs_sets = [
        set(customer_data["rfcs"])
        for customer_data in rfc_list
        if customer_data["rfcs"]
    ]

    if not all_rfcs_sets:
        return Err(
            "No se puede crear el pago parcial. No hay RFCs registrados para los clientes."
        )

    common_rfcs = set.intersection(*all_rfcs_sets)

    if not common_rfcs:
        return Err(
            "No se puede crear el pago parcial. Los clientes no comparten al menos un RFC en común."
        )

    return Ok("RFCs validados correctamente")