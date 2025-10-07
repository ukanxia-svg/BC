import json
import logging
import pendulum
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
from result import Err, Ok
from uuid_extensions import uuid7

from application.actions.payments.payments_action import (
    fill_domain_payment,
    fill_domain_bank_deposit,
)
from application.actions.custom_action import register_action
from application.events_manager import DOMAIN_EVENTS
from domain.entities.filter import FilterBilling
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment
from domain.repositories.base_repository import BaseRepository
from domain.repositories.payments.payment_transfer import \
    PaymentTransferRepository
from domain.repositories.payments.payments import (
    BankDepositRepository,
    CatTaxesRepository,
    PaymentRepository,
)
from domain.utils.constants import TZ, Subsidiaries, Events
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.response_message import ErrorMessage
from domain.utils.status_enums import Pagos, PagosCopan
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

def is_valid_int(value):
    try:
        int(value)
        return True
    except Exception:
        return False

def execute_action(action_name, repository_method, *args, **kwargs):
    try:
        with SessionManager() as session_manager:
            repository = PaymentTransferRepository(session_manager)
            results = getattr(repository, repository_method)(*args, **kwargs)
            return Ok(results)
    except Exception as e:
        logger.error(f"Error at {action_name} action: {str(e)}")
        return {"error": str(e)}
    
@register_action("billing-collect.get-corporate-payments.list.in")
def get_list_corporate_payments(data, context):
    try:
        filter = FilterBilling(**data)
        return execute_action(
            "get_list_corporate_payments",
            "get_list_corporate_payments", filter, context,
        )
    except Exception as e:
        logger.error(
            f"\nError at get_list_corporate_payments: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}
    
@register_action("billing-collect.get-subsidiaries-names.list.in")
def get_subsidiaries_names_list(data, context):
    try:
        return execute_action(
            "get_subsidiaries_names_list",
            "get_list_subsidiaries_names", data, context
        )
    except Exception as e:
        logger.error(
            f"\nError at get_subsidiaries_list: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}
    

@register_action("billing-collect.get-associated-payments.list.in")
def get_associated_payments(data, context):
    try:
        id = data.get("payment_id")
        if not id:
            return {"error": "payment_id not provided"}
        return execute_action(
            "get_associated_payments", "get_associated_payments", id, context
        )
    except Exception as e:
        logger.error(
            f"\nError at get_associated_payments: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.debug-payment.update.in")
def debug_bank_deposit(data, context):
    try:
        payment_id = data.get("debug_payment_id")
        if not payment_id:
            return {"error": "payment_id not provided"}
        result = execute_action(
            "debug_payment", "debug_payment", payment_id, context
        )

        if isinstance(result, Ok):
            logger.info("Debug Bank Deposit data OUT: %s",
            json.dumps(result.value, indent=4, default=str))

            DOMAIN_EVENTS[context["event"]][0]["data"] = deep_type_to_string(
                result.value
            )

        return Ok(f"Update correcto - {datetime.now().isoformat()}")
    except Exception as e:
        logger.error(f"\nError at debug_payment: {str(e)}, data: {data}\n")
        return {"error": str(e)}

@register_action("billing-collect.customer-associate-payment.update.in")
def associate_customer(data, context):
    try:
        if not data:
            return {"error": "payment data not provided"}
        result = execute_action(
            "associate_customer", "associate_customer", data, context
        )

        event, data_out, external_id = result.value 

        logger.info("Associate customer data OUT: %s",
        json.dumps(result.value, indent=4, default=str))

        if external_id or event == Events.TRANSFER_DESASSOCIATE_CUSTOMER.value:
            DOMAIN_EVENTS[context["event"]] = [
                {"event": event, "data": deep_type_to_string(data_out)}
            ]

            return Ok("associate correctly")

        return Err("Pago no tiene external_id")
    except Exception as e:
        logger.error(f"\nError at associate_customer: {str(e)}, data: {data}\n")
        return {"error": str(e)}


@register_action("billing-collect.edit-payment.update.in")
def edit_payment(data, context):
    try:
        edit_payment = data.get("modified_payment", [])
        edit_transfer = data.get("edit_payment_body", [])
        if not edit_payment and not edit_transfer:
            return {"error": "payments not provided"}
        
        if edit_payment:
            function = "edit_transfer_origin"
            payments = edit_payment
        elif edit_transfer:
            function = "edit_transfer"
            payments = edit_transfer
        validation_error = _validate_and_process_payments(payments)
        if validation_error:
            return validation_error
        
        results = execute_action("edit_payment", function, payments, context)
        new_payment, result, event = results.value

        if isinstance(result, dict) and "error" in result:
            return result
        
        response_error, new_result = _handle_new_payment_data(context, new_payment)
        if response_error:
            return response_error
        
        if new_result:
            result = new_result
        
        _log_successful_edit_result(results, result, context, event)
        
        return Ok("Bank deposit editado correctamente - " + datetime.now().isoformat())
        
    except Exception as e:
        logger.error(f"\nError at edit_payment: {str(e)}, data: {data}\n")
        return {"error": str(e)}


def _validate_and_process_payments(payments):
    for payment in payments:
        error = _process_single_payment(payment)
        if error:
            return error
    return None


def _process_single_payment(payment):
    total_amount_error = _process_total_amount(payment)
    if total_amount_error:
        return total_amount_error
    
    _process_operation_number(payment)
    _process_exchange_type(payment)
    
    return None


def _process_total_amount(payment):
    if not _has_payment_total_amount(payment):
        return None
        
    try:
        payment["total_amount"] = Decimal(payment["total_amount"])
        return None
    except Exception:
        return {
            "error": (
                "Invalid total_amount value: ", 
                {payment['total_amount']}
            )
        }


def _has_payment_total_amount(payment):
    return "total_amount" in payment and payment["total_amount"]


def _process_operation_number(payment):
    if "operation_number" in payment:
        payment["operation_number"] = (
            int(payment["operation_number"])
            if is_valid_int(payment["operation_number"])
            else 0
        )


def _process_exchange_type(payment):
    if _has_exchange_type(payment):
        payment["exchange_type"] = (
            Decimal(payment["exchange_type"])
            if is_valid_int(payment["exchange_type"])
            else 0
        )

def _has_exchange_type(payment):
    return "exchange_type" in payment and payment["exchange_type"]


def _handle_new_payment_data(context, new_payment):
    if new_payment:
        response = build_payment_data(context, new_payment)
        if isinstance(response, Err):
            return response, None
        
        return None, response.value
    
    return None, None

def _log_successful_edit_result(results, result, context, event):
    if isinstance(results, Ok):
        logger.info(
            " Edit Bank Deposit data OUT: %s",
            json.dumps(result, indent=4, default=str),
        )

        DOMAIN_EVENTS[context["event"]] = [
            {"event": event, "data": deep_type_to_string(result)}
        ]

@register_action("billing-collect.bank-deposit.update.in")
def payment_transfer(data, context):
    try:
        update_origin = data.get("edit_payment_body", [])
        payments_to_update = data.get("modified_payment", [])

        response = None
        if update_origin:
            result = execute_action(
                "payment_transfer", "update_status_origin", update_origin, context
            )

            if isinstance(result, Ok):
                DOMAIN_EVENTS[context["event"]] = [
                    {"event": Events.TRANSFER_UPDATED.value, "data": deep_type_to_string(result.value)}
                ]
            else:
                response = result.value

            response = Ok("Pagos creados correctamente")

        elif payments_to_update:
            validation_error = _validate_and_process_payment_updates(payments_to_update)
            if validation_error:
                response = validation_error

            isLocal = _determine_local_status(payments_to_update)

            result = execute_action(
                "payment_transfer", "payment_transfer", payments_to_update, context
            )

            processing_error = _process_payment_results(context, result, isLocal)
            if processing_error:
                response = processing_error
            else:
                response = Ok("Pagos creados correctamente")
        else:
            return {"error": "payments not provided"}
        
        return response
        
    except Exception as e:
        logger.error(
            f"\nError at update_payments action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

def _validate_and_process_payment_updates(payments_to_update):
    for payment in payments_to_update:
        error = _process_single_payment_update(payment)
        if error:
            return error
    return None


def _process_single_payment_update(payment):
    total_amount_error = _process_payment_total_amount(payment)
    if total_amount_error:
        return total_amount_error
    
    _process_payment_operation_number(payment)
    _process_payment_exchange_type(payment)
    
    return None


def _process_payment_total_amount(payment):
    if not _has_payment_total_amount(payment):
        return None
        
    try:
        payment["total_amount"] = payment["total_amount"]
        return None
    except Exception:
        return {
            "error": (
                "Invalid total_amount value: ",
                {payment['total_amount']}
            )
        }

def _process_payment_operation_number(payment):
    if "operation_number" in payment:
        payment["operation_number"] = (
            payment["operation_number"]
            if is_valid_int(payment["operation_number"])
            else "0"
        )


def _process_payment_exchange_type(payment):
    if _has_exchange_type(payment):
        payment["exchange_type"] = (
            payment["exchange_type"]
            if is_valid_int(payment["exchange_type"])
            else "0"
        )




def _determine_local_status(payments_to_update):
    for payment in payments_to_update:
        if _is_local_payment(payment):
            return 1
    return 0


def _is_local_payment(payment):
    return (payment.get("sucursal_destino", None) != 
            Subsidiaries.NACIONAL.value)


def _process_payment_results(context, payments, isLocal):
    if not _is_successful_payment_result(payments):
        return _handle_payment_error(payments)
    
    dataPayment = payments.value
    result = build_payment_data(context, dataPayment)
    
    if isinstance(result, Ok):
        _handle_successful_payment_events(context, result, isLocal)
        _log_payment_transfer_success(dataPayment)
    
    return None


def _is_successful_payment_result(payments):
    if not isinstance(payments, Ok):
        return False
    
    dataPayment = payments.value
    return not (isinstance(dataPayment, dict) and 
                bool(dataPayment.get("error", "")))


def _handle_payment_error(payments):
    logger.error(
        "\nError at create Bank_deposit: ",
        {payments.value.get('error', '')}
    )
    return Err(
        f"Problema con datos del pago: {payments.value.get('error', '')}"
    )


def _handle_successful_payment_events(context, result, isLocal):
    event = Events.TRANSFER_LOCAL_CREATED.value if isLocal else Events.TRANSFER_NATIONAL_CREATED.value

    DOMAIN_EVENTS[context["event"]] = [
        {"event": event, "data": deep_type_to_string(result.value)}
    ]

def _log_payment_transfer_success(dataPayment):
    logger.info(
        "New transfer data OUT: %s",
        json.dumps(dataPayment, indent=4, default=str)
    )


def build_payment_data(context, bank_deposit):
    payments = []
    bank_deposit_out = []
    logger.info("Building payment and bank deposit to save")

    try:
        with SessionManager() as session_manager:
            for data in bank_deposit:
                payment_id = str(uuid7())

                bank_deposit_date = str(data.get("bank_deposit_date", None))
                payment_date = None
                if bank_deposit_date:
                    utc_time = datetime.fromisoformat(bank_deposit_date)
                    local_time = utc_time.astimezone(
                        ZoneInfo("America/Mexico_City")
                    )
                    payment_date = local_time.strftime(
                        "%Y-%m-%dT%H:%M:%S.%f%z"
                    )

                total = Decimal(data.get("total_amount"))
                subtotal_amount = total
                tax_amount = 0
                if data.get("cat_tax_id"):
                    tax_repository = CatTaxesRepository(session_manager)
                    tax = tax_repository.get_cat_taxes(data.get("cat_tax_id"))
                    _subtotal_amount = total / (1 + Decimal(tax.tax_number))
                    subtotal_amount = round(_subtotal_amount, 2)
                    _tax_amount = total - subtotal_amount
                    tax_amount = round(_tax_amount, 2)

                data["payment_id"] = payment_id
                data["total_amount"] = round(total, 2)
                data["subtotal_amount"] = subtotal_amount
                data["tax_amount"] = tax_amount
                data["balance"] = round(total, 2)
                data["payment_date"] = payment_date
                data["exchange_type"] = "1"
                data["description"] = data.get("concept", "")
                data["created_by"] = context.get("email", "")
                data["created_at"] = pendulum.now(TZ)
                data["updated_by"] = context.get("email", "")
                data["updated_at"] = pendulum.now(TZ)

                filtered_data = {
                    k: v
                    for k, v in data.items()
                    if k in BankDeposit.__table__.columns.keys()
                }
                data_bank_deposit = BankDeposit(**filtered_data)

                data_bank_deposit.bank_deposit_date = data.get("payment_date")
                try:
                    data_bank_deposit.bank_deposit_date = datetime.strptime(
                        (payment_date), "%Y-%m-%dT%H:%M:%S.%f%z"
                    )
                    data["payment_date"] = data_bank_deposit.bank_deposit_date
                except (ValueError, TypeError) as e:
                    logger.error(f"Invalid payment_date format: {payment_date}, error: {e}")
                    raise ValueError(f"Invalid payment_date format: {payment_date}")
                data_bank_deposit.object_status_id = (
                    Pagos.ASOCIADO_COPAN.value
                    if data.get("customer_id") is not None
                    else PagosCopan.CREADO.value
                )

                payment_fields = Payment.__fields__.keys()
                filtered_data = {
                    k: v for k, v in data.items() if k in payment_fields
                }
                data_payment = Payment(**filtered_data)
                data_payment.object_status_id = Pagos.CREADO_COPAN.value
                data_payment.object_status_id = (
                    Pagos.SIN_APLICAR_COPAN.value
                    if data.get("customer_id") is not None
                    else PagosCopan.CREADO.value
                )

                bank_deposit_repository = BankDepositRepository(session_manager)

                exist_bank_deposit = (
                    bank_deposit_repository.validate_bank_deposit_exist(
                        data_bank_deposit, True
                    )
                )

                if exist_bank_deposit != []:
                    return Err(
                        f"Payment_with_reference_{exist_bank_deposit[0].reference_bankfeed}"
                        f"_and_station_{exist_bank_deposit[0].name}"
                        f"_already_exists_in_year_{exist_bank_deposit[0].year}"
                    )

                bank_deposit_repository.deposit_add(data_bank_deposit)

                payment_repository = PaymentRepository(session_manager.session)
                payment_repository.payment_add(data_payment)

                try:
                    logger.info(f"payment Guardado: {data_payment.payment_id}")
                    payment_result = payment_repository.get_payment_id(
                        data_payment.payment_id
                    )
                    payment_result = fill_domain_payment(payment_result)
                    bank_deposit_result = bank_deposit_repository.get_payment_id(
                        data_bank_deposit.bank_deposit_id
                    )
                    bank_deposit_result = fill_domain_bank_deposit(
                        bank_deposit_result
                    )

                    payments.append(payment_result)
                    bank_deposit_out = bank_deposit_result

                    logger.info(
                        " new payment: %s",
                        json.dumps(payment_result, indent=4, default=str),
                    )
                except Exception as e:
                    logger.error(f"payment_create_in: {e}")
                    return Err(ErrorMessage.PAYMENT_NO_FOUND.value)

    except Exception as e:
        msjError = "Error al crear el pago: " + " Error: " + str(e)
        logger.error(msjError)
        return Err(msjError)
           
    result_data = {
        "payment": payments,
        "bank_deposit": bank_deposit_out,
    }

    logger.info(
        "Data OUT:%s", json.dumps(result_data, indent=4, ensure_ascii=False)
    )

    return Ok(result_data)

@register_action("billing-collect.payment-manual-local.create.in")
def create_payment_local(data, context):
    try:
        bank_deposit_id = data.get("bank_deposit_id")
        if not bank_deposit_id:
            return {"error": "bank_deposit not provided"}
        result = execute_action(
            "create_payment_local", "get_data_payment", bank_deposit_id, context
        )

        payment_id = result.value.get("payment_id", None)
        subsidiary_id = result.value.get("subsidiary_id", None)
        data_out = {
            "payment": [{"payment_id": payment_id, "bank_deposit_id": bank_deposit_id}]
        }

        if result.is_ok() and payment_id:
            event = Events.PAYMENT_ASSOCIATE.value if str(subsidiary_id) == Subsidiaries.NACIONAL.value else Events.PAYMENT_MANUAL_LOCAL.value

            DOMAIN_EVENTS[context["event"]] = [
                {"event": event, "data": deep_type_to_string(data_out)}
            ]
            return Ok("Payment created correctly - " + datetime.now().isoformat())

        return Err("No data found for the provided bank_deposit_id")
    except Exception as e:
        logger.error(
            f"\nError at create_payment_local: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}