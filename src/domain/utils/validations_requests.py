from decimal import ROUND_HALF_UP, Decimal
from result import Err
from domain.utils.response_message import ErrorMessage
from domain.utils.constants import (
    REQUIRED_PRIMARY_FIELDS,
    REQUIRED_INVOICE_FIELDS,
    REQUIRED_PAYMENT_FIELDS,
    FILTERS_PAYMENT_INVOICE,
    SIZES_PER_PAGE,
    RangeTolerance,
    DecimalsLimits,
)
from domain.utils.requests import RequestRPaymentInvoice
from domain.entities.filter import FilterPaymentInvoice
import pendulum
from datetime import datetime


def parse_request_payment_invoice_list(request: dict) -> RequestRPaymentInvoice | Err:

    try:

        if request is None or len(request.keys()) == 0:
            return Err(ErrorMessage.EMPTY_DATA.name)
        else:
            for key in FILTERS_PAYMENT_INVOICE:
                if key not in request.keys():
                    return Err(f"{ErrorMessage.KEY_NOT_FOUND_OR_EMPTY.name}: {key}")

        #if "date_init" not in request and "date_end" not in request:
        #    return Err(f"{ErrorMessage.INIT_OR_END_DATE_IS_REQUIRED.name}")

        if "company_id" not in request and "customer_id" not in request:
            return Err(f"{ErrorMessage.COMPANY_OR_CUSTOMER_IS_REQUIRED.name}")

        if "date_init" in request and "date_end" in request:
            oldformat = "%d/%m/%Y"
            d_start = datetime.strptime(request["date_init"], oldformat)
            starting = d_start.strftime("%Y-%m-%d")
            
            d_end = datetime.strptime(request["date_end"], oldformat)
            ending = d_end.strftime("%Y-%m-%d")

            date_init = pendulum.parse(starting, strict=False)
            date_end = pendulum.parse(ending, strict=False)

            if not (date_end >= date_init):
                return Err(
                    f"{ErrorMessage.DATE_END_MUST_BE_MAJOR_OR_EQUAL_THAN_DATE_INIT.name}"
                )

        page = request["page"]
        per_page = request["per_page"]

        if per_page not in SIZES_PER_PAGE:

            return Err(f"{ErrorMessage.SIZE_PER_PAGE_NOT_ALLOWED.name}")

        if page == 0:

            return Err(f"{ErrorMessage.PAGE_ZERO_NOT_ALLOWED}")

        return FilterPaymentInvoice(**request)

    except Exception as e:
        return Err(e)


def parse_request_create_payment_invoice(request: dict) -> RequestRPaymentInvoice | Err:

    if request is None or len(request.keys()) == 0:
        return Err(ErrorMessage.EMPTY_DATA.name)

    else:
        for key in REQUIRED_PRIMARY_FIELDS:
            if key not in request.keys() or request[key] == "":
                return Err(f"{ErrorMessage.KEY_NOT_FOUND_OR_EMPTY.name}: {key}")

    payments_list = request["payments_list"]
    invoices_list = request["invoices_list"]

    exist_exchange_rate = (
        request["exist_exchange_rate"]
        if request.get("exist_exchange_rate", None)
        else False
    )

    if exist_exchange_rate == True and request.get("conversion_type_id", None) is None:

        return Err(f"{ErrorMessage.KEY_NOT_FOUND_OR_EMPTY.name}: conversion_type_id")

    for item in invoices_list:

        for key in REQUIRED_INVOICE_FIELDS:

            if key not in item.keys():

                return Err(f"{ErrorMessage.KEY_NOT_FOUND_OR_EMPTY_I.name} : {key}")

        if exist_exchange_rate == True and item.get("exchange_rate", None) is None:

            return Err(f"{ErrorMessage.KEY_NOT_FOUND_OR_EMPTY_I.name} : exchange_rate")

    for item in payments_list:

        for key in REQUIRED_PAYMENT_FIELDS:

            if key not in item.keys():

                return Err(f"{ErrorMessage.KEY_NOT_FOUND_OR_EMPTY_P.name} : {key}")

    if len(invoices_list) >= 2 & len(payments_list) >= 2:

        return Err(ErrorMessage.MANY_TO_MANY_NOT_ALLOWED.name)

    exist_iva_diff_in_payments = (
        True
        if list(
            filter(lambda x: x["tax_id"] != payments_list[0]["tax_id"], payments_list)
        )
        else False
    )

    if exist_iva_diff_in_payments:
        return Err(ErrorMessage.TAXES_DIFF_PAYMENTS.name)

    exist_iva_diff_in_invoices = (
        True
        if list(
            filter(lambda x: x["tax_id"] != invoices_list[0]["tax_id"], invoices_list)
        )
        else False
    )

    if exist_iva_diff_in_invoices:
        return Err(ErrorMessage.TAXES_DIFF_INVOICES.name)

    exist_diff_taxes_payments_vs_invoices = (
        True
        if list(
            filter(lambda x: x["tax_id"] != payments_list[0]["tax_id"], invoices_list)
        )
        else False
    )

    if exist_diff_taxes_payments_vs_invoices:
        return Err(ErrorMessage.TAXES_DIFF_INVOICES_PAYMENTS.name)

    if not exist_exchange_rate:

        map_payments_list = list(
            map(lambda x: Decimal(x["amount_relate_payment"]), payments_list)
        )
        amounts_sum_payments = sum(map_payments_list)

        map_invoices_list = list(
            map(lambda x: Decimal(x["amount_relate_invoice"]), invoices_list)
        )
        amounts_sum_invoices = sum(map_invoices_list)

        valid_amounts = check_allowed_decimals(
            amounts_sum_payments, amounts_sum_invoices
        )

        if not valid_amounts:
            return Err(ErrorMessage.NOT_MATCH_MOUNTS_PAYMENTS_INVOICES.name)

    else:
        map_payments_list = list(
            map(lambda x: Decimal(x["amount_relate_payment"]), payments_list)
        )
        amounts_sum_payments = sum(map_payments_list)

        map_invoices_list = list(
            map(
                lambda x: summation_values_exchange_rate(
                    x, request["conversion_operator"]
                ),
                invoices_list,
            )
        )
        amounts_sum_invoices = sum(map_invoices_list)

        valid_amounts = check_allowed_decimals_with_exchange_rate(
            amounts_sum_payments, amounts_sum_invoices
        )

        if not valid_amounts:
            return Err(ErrorMessage.NOT_MATCH_MOUNTS_PAYMENTS_INVOICES.name)

    try: 
        result =  RequestRPaymentInvoice(
            **{"exist_exchange_rate": exist_exchange_rate, **request}
        )
        return result
    except Exception as e:
        return Err(str(e))

def round_two_decimals(value):
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def is_within_amount_range(payment_amount, invoice_amount, min_tolerance, max_tolerance):
    if payment_amount is None or invoice_amount is None:
        return False

    payment_amount = round_two_decimals(payment_amount)
    invoice_amount = round_two_decimals(invoice_amount)

    difference = abs(payment_amount - invoice_amount)
    return min_tolerance <= difference <= max_tolerance

def check_allowed_decimals_with_exchange_rate(sum_payments: Decimal, sum_invoices: Decimal):

    result_rest = round(Decimal(sum_payments - sum_invoices), 2)

    if sum_payments and sum_invoices:
        if (
            result_rest >= DecimalsLimits.LEFT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE.value
            and result_rest
            <= DecimalsLimits.RIGHT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE.value
        ):
            return True

    return False


def check_allowed_decimals(sum_payments: Decimal, sum_invoices: Decimal):

    result_rest = round(Decimal(sum_payments - sum_invoices), 2)

    if sum_payments and sum_invoices:
        if (
            result_rest >= DecimalsLimits.LEFT_LIMIT_ALLOWED.value
            and result_rest <= DecimalsLimits.RIGHT_LIMIT_ALLOWED.value
        ):
            return True

    return False


def summation_values_exchange_rate(invoice, conversion_operator):
    operation_result = 0

    if invoice["amount_relate_invoice"]:
        match conversion_operator:
            case "*":
                operation_result = Decimal(invoice["amount_relate_invoice"]) * Decimal(
                    invoice["exchange_rate"]
                )
            case "/":
                operation_result = Decimal(invoice["amount_relate_invoice"]) / Decimal(
                    invoice["exchange_rate"]
                )

            case _:
                operation_result = 0

    return operation_result
