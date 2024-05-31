from result import Ok, Err
from domain.utils.constants import ErrorCode, TZ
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
    RelationshipPaymentInvoiceRepository,
)
from datetime import datetime
from domain.entities.filter import FilterBilling, UpdateCustomer
from domain.utils.replace_to_str import replace_to_str
from application.actions.custom_action import register_action
from infrastructure.session_transaction import session_transaction
from domain.utils.response_message import ErrorMessage, OkMessage
from domain.utils.responses import ResponseInvoice, ResponsePayment, Pagination
from domain.utils.validations_requests import (
    parse_request_create_payment_invoice,
    parse_request_payment_invoice_list,
)
import pendulum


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


@register_action("billing-collect.payment.create.in")
def payment_create_in(information, context):
    with SessionManager() as session_manager:
        data_payment = Payment(**information)
        tax = CatTaxesRepository(session_manager).get_cat_taxes(data_payment.cat_tax_id)
        tax_amount = data_payment.total_amount * tax.tax_number
        data_payment.subtotal_amount = data_payment.total_amount - tax_amount
        data_payment.object_status_id = "018ef37c-244c-7c98-9730-cd609b2e57ac"
        data_payment.subsidiary_id = "a6c95600-4146-431d-afe8-5fa5a6048725"
        payment_repository = PaymentRepository(session_manager)
        payment_repository.payment_add(data_payment)

        return Ok("Payment created")


@register_action("billing-collect.partial-payment.create.in")
@session_transaction
def partial_payment_create_in(information, context):
    session = context.get("session")
    payments_data = information["payments"]
    payments_dicts = []
    update = {}
    with SessionManager() as session_manager:
        tax_repository = CatTaxesRepository(session_manager)

    for payment_info in payments_data:
        if "payment_id" in payment_info and len(payment_info) == 1:
            update_data = {"object_status_id": "018ef37d-828a-7207-af1f-0c3aaa54db39"}
            update = {payment_info["payment_id"]: update_data}
        else:
            tax = tax_repository.get_cat_taxes(payment_info.get("cat_tax_id"))
            tax_amount = payment_info.get("total_amount") * tax.tax_number
            subtotal_amount = payment_info.get("total_amount") - tax_amount

            payment_dict = payment_info.copy()
            payment_dict.update(
                {
                    "subtotal_amount": subtotal_amount,
                    "tax_amount": tax_amount,
                    "subsidiary_id": "a6c95600-4146-431d-afe8-5fa5a6048725",
                    "object_status_id": "018ef37c-426d-7221-a76b-45d3cdfcc882",
                }
            )

            payments_dicts.append(payment_dict)
    if len(payments_data) == 1 and len(payment_info) != 1:
        PaymentRepository(session).update_payment(payments_dicts[0])
    else:
        PaymentRepository(session).bulk_insert_partials(payments_dicts)

    PaymentRepository(session).update_payment_object_status(update)

    return Ok("Partial created")


@register_action("billing-collect.payment.list.in")
@session_transaction
def get_payment_list(filters, context):
    try:
        session = context.get("session")
        filters_billing = FilterBilling(**filters)

        payments = PaymentRepository(session).get_payment_list(filters_billing)

        if not payments:
            return Ok([])
        return Ok(payments)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")



@register_action("billing-collect.payment.debug.in")
@session_transaction
def debug_payment(payment_info, context):
    session = context.get("session")
    payment_dict = payment_info.copy()
    payment_dict.update(
        {
            "object_status_id": "018ef37c-938e-7ad0-9528-50c28ead6377",
        }
    )
    PaymentRepository(session).update_payment(payment_dict)
    return Ok("Debug created")


@register_action("billing-collect.payment.disassociate.in")
@session_transaction
def disassociate_payment(payment_info, context):
    session = context.get("session")
    payment_dict = payment_info.copy()
    payment_dict.update(
        {
            "object_status_id": "018ef37c-938e-7ad0-9528-50c28ead6377",
            "customer_id": None,
            "total_amount": None,
            "subtotal_amount": None,
            "cat_tax_id": None,
            "tax_amount": None,
            "object_status_id": "018ef37c-244c-7c98-9730-cd609b2e57ac",
        }
    )
    PaymentRepository(session).update_payment(payment_dict)
    return Ok("Debug created")


@register_action("billing-collect.relate-invoices.list.in")
def get_invoices_to_relate(_filterspaymentinvoice, context):

    filters_args = parse_request_payment_invoice_list(_filterspaymentinvoice)

    invoices: list[ResponseInvoice] = []

    if isinstance(filters_args, Err):
        return filters_args

    session = SessionManager().session
    with session.begin():

        invoices_result = RelationshipPaymentInvoiceRepository(
            session
        ).get_invoices_list(filters_args)

        for invoice in invoices_result["invoices"]:
            invoice_date = pendulum.parse(str(invoice.invoice_date), strict=False)

            invoices.append(
                ResponseInvoice(
                    invoice_id=invoice.invoice_id,
                    folio=invoice.folio,
                    amount=invoice.subtotal,
                    amount_related=invoice.amount_related,
                    amount_to_relate=(
                        float(invoice.subtotal) - float(invoice.amount_related)
                        if invoice.amount_related
                        else invoice.subtotal
                    ),
                    tax_id=invoice.tax_id,
                    tax_percentage=invoice.short_name,
                    company_id=invoice.company_id,
                    company_name=invoice.company_name,
                    customer_id=invoice.customer_id,
                    currency_symbol=invoice.currency_symbol,
                    currency_name=invoice.currency_name,
                    currency_id=invoice.currency_id,
                    invoice_status=invoice.invoice_status,
                    object_status_id=invoice.object_status_id,
                    invoice_date=str(invoice.invoice_date),
                )
            )

        parsed_invoices = [item.model_dump() for item in invoices]
        parsed_invoices = [replace_to_str(item) for item in parsed_invoices]

        invoices_pagination = Pagination(
            total_records=invoices_result["invoices_total_records"],
            page=filters_args.page,
            per_page=filters_args.per_page,
        )

    return Ok(
        {"invoices": parsed_invoices, "pagination": invoices_pagination.model_dump()}
    )


@register_action("billing-collect.relate-payments.list.in")
def get_payments_to_relate(_filterspaymentinvoice, context):

    filters_args = parse_request_payment_invoice_list(_filterspaymentinvoice)

    if isinstance(filters_args, Err):
        return filters_args

    payments: list[ResponsePayment] = []

    session = SessionManager().session
    with session.begin():

        payments_result = RelationshipPaymentInvoiceRepository(
            session
        ).get_payments_list(filters_args)

        for payment in payments_result["payments"]:

            payment_date_timestamp = pendulum.parse(
                str(payment.payment_date), strict=False
            )

            payments.append(
                ResponsePayment(
                    payment_date=str(payment.payment_date),
                    payment_id=payment.payment_id,
                    company_id=payment.company_id,
                    amount=payment.subtotal_amount,
                    amount_related=payment.amount_related,
                    amount_to_relate=(
                        payment.subtotal_amount - float( payment.amount_related)
                        if payment.amount_related
                        else payment.subtotal_amount
                    ),
                    tax_id=payment.tax_id,
                    tax_percentage=payment.short_name,
                    financial_expense=payment.financial_expense,
                    retention=payment.retention,
                    currency_symbol=payment.currency_symbol,
                    currency_name=payment.currency_name,
                    currency_id=payment.currency_id,
                    customer_id=payment.customer_id,
                    sap_reference=payment.reference_bankfeed,
                    payment_status=payment.payment_status,
                    object_status_id=payment.object_status_id,
                )
            )

        parsed_payments = [item.model_dump() for item in payments]
        parsed_payments = [replace_to_str(item) for item in parsed_payments]

        payments_pagination = Pagination(
            total_records=payments_result["payments_total_records"],
            page=filters_args.page,
            per_page=filters_args.per_page,
        )

    return Ok(
        {"payments": parsed_payments, "pagination": payments_pagination.model_dump()}
    )


@register_action("billing-collect.relationship-payment-invoice.create.in")
def create_relationship_payment_invoice(payload_data, context):

    data = parse_request_create_payment_invoice(payload_data)

    if isinstance(data, Err):
        return data

    session = SessionManager().session
    with session.begin():

        try:

            relationship_payment_invoice = RelationshipPaymentInvoiceRepository(session)

            if len(data.invoices_list) >= len(data.payments_list):

                for invoice in data.invoices_list:

                    payment_date_timestamp = pendulum.parse(
                        data.payments_list[0].payment_date, strict=False
                    )

                    invoice_amount_available, amount_to_relate_invoice = (
                        verify_result_invoice(data, relationship_payment_invoice, invoice.invoice_id)
                    )

                    payment_amount_available, amount_to_relate_payment = (
                        verify_result_payment(data,relationship_payment_invoice, data.payments_list[0].payment_id)
                    )

                    if invoice_amount_available and payment_amount_available:

                        (
                            amount_incomning_is_superior_invoice,
                            amount_incomning_is_superior_payment,
                        ) = verify_incoming_amount(data, invoice, invoice.amount_relate_invoice, str(amount_to_relate_invoice),str(amount_to_relate_payment),
                        )

                        if (
                            amount_incomning_is_superior_invoice
                            and amount_incomning_is_superior_payment
                        ):

                            payment_invoice_model = relationship_payment_invoice.get_relationship_payment_invoice(
                                invoice.invoice_id, data.payments_list[0].payment_id
                            )

                            if payment_invoice_model is None:

                                payment_invoice_row = {
                                    "payment_invoice_id": uuid7(),
                                    "payment_id": data.payments_list[0].payment_id,
                                    "invoice_id": invoice.invoice_id,
                                    "company_id": data.company_id,
                                    "customer_id": data.customer_id,
                                    "subsidiary_id": data.subsidiary_id,
                                    "payment_date": payment_date_timestamp.in_tz(TZ),
                                    "amount_related": cal_exchange_rate_invoice(invoice, data),
                                    "conversion_type_id": (
                                        data.conversion_type_id
                                        if data.exist_exchange_rate == True
                                        else None
                                    ),
                                    "exchange_rate": (
                                        invoice.exchange_rate
                                        if data.exist_exchange_rate == True
                                        else None
                                    ),
                                    "reference_bankfeed": data.payments_list[0].reference_bankfeed,
                                    "tax_id": invoice.tax_id,
                                    "cat_moneda_sat_id": data.currency_id,
                                    "created_by": data.created_by,
                                    "updated_by": data.created_by,
                                    "payment_invoice_relation_date": formatted_date(
                                        data.payment_invoice_relation_date
                                    ),
                                }

                                relationship_payment_invoice.create_relationship_payment_invoice(
                                    payment_invoice_row
                                )

                            else:

                                
                                raise Exception(
                                    ErrorMessage.RELATIONSHIP_ALREADY_EXISTS.name
                                )

                            invoice_amount_available, amount_to_relate_invoice = (
                                verify_result_invoice(data,relationship_payment_invoice,invoice.invoice_id)
                            )

                            relationship_payment_invoice.update_invoice_status(
                                invoice.invoice_id,
                                data.created_by,
                                invoice_amount_available,
                            )

                        elif not amount_incomning_is_superior_invoice:

                            raise Exception(
                                ErrorMessage.INCOM_AMOUNT_EXCEED_INVOICE.name
                            )

                        elif not amount_incomning_is_superior_payment:

                            raise Exception(
                                ErrorMessage.INCOM_AMOUNT_EXCEED_PAYMENT.name
                            )

                    elif not invoice_amount_available:

                        raise Exception(ErrorMessage.INVOICE_FULL_AMOUNT.name)

                    elif not payment_amount_available:

                        raise Exception(ErrorMessage.PAYMENT_FULL_AMOUNT.name)
                
                
                payment_amount_available, _ = (verify_result_payment(data ,relationship_payment_invoice, data.payments_list[0].payment_id))
                
                
                relationship_payment_invoice.update_only_payment(data, payment_amount_available)
                relationship_payment_invoice.store_data()

                return Ok({"status": OkMessage.SUCCESSFULL_OPERATION.name})

            else:

                for payment in data.payments_list:

                    payment_date_timestamp = pendulum.parse(
                        payment.payment_date, strict=False
                    )


                    invoice_amount_available, amount_to_relate_invoice = (
                        verify_result_invoice(data,relationship_payment_invoice, data.invoices_list[0].invoice_id)
                    )


                    payment_amount_available, amount_to_relate_payment = (
                        verify_result_payment(data ,relationship_payment_invoice, payment.payment_id)
                    )

                    if invoice_amount_available and payment_amount_available:

                        (
                            amount_incomning_is_superior_invoice,
                            amount_incomning_is_superior_payment,
                        ) = verify_incoming_amount_in_payments(
                            data, data.invoices_list[0],
                            payment.amount_relate_payment,
                            str(amount_to_relate_invoice),
                            str(amount_to_relate_payment),
                        )

                        if (
                            amount_incomning_is_superior_invoice
                            and amount_incomning_is_superior_payment
                        ):

                            payment_invoice_model = relationship_payment_invoice.get_relationship_payment_invoice(
                                data.invoices_list[0].invoice_id, payment.payment_id
                            )

                            if payment_invoice_model is None:

                                payment_invoice_row = {
                                    "payment_invoice_id": uuid7(),
                                    "payment_id": payment.payment_id,
                                    "company_id": data.company_id,
                                    "customer_id": data.customer_id,
                                    "subsidiary_id": data.subsidiary_id,
                                    "invoice_id": data.invoices_list[0].invoice_id,
                                    "payment_date": payment_date_timestamp.in_tz(TZ),
                                    "amount_related": cal_exchange_rate_payment(payment, data),
                                    "conversion_type_id": (
                                        data.conversion_type_id
                                        if data.exist_exchange_rate == True
                                        else None
                                    ),
                                    "exchange_rate": (
                                        data.invoices_list[0].exchange_rate
                                        if data.exist_exchange_rate == True
                                        else None
                                    ),
                                    "reference_bankfeed": payment.reference_bankfeed,
                                    "tax_id": payment.tax_id,
                                    "cat_moneda_sat_id": data.currency_id,
                                    "created_by": data.created_by,
                                    "updated_by": data.created_by,
                                    "payment_invoice_relation_date": formatted_date(
                                        data.payment_invoice_relation_date
                                    ),
                                }

                                relationship_payment_invoice.create_relationship_payment_invoice(
                                    payment_invoice_row
                                )

                            else:
                                raise Exception(
                                    ErrorMessage.RELATIONSHIP_ALREADY_EXISTS.name
                                )


                            payment_amount_available, amount_to_relate_payment = (
                                            verify_result_payment(data ,relationship_payment_invoice, payment.payment_id)
                                        )
                            relationship_payment_invoice.update_payment_status(
                                payment.payment_id,
                                data.created_by,
                                payment_amount_available,
                            )

                        elif not amount_incomning_is_superior_invoice:

                            raise Exception(
                                ErrorMessage.INCOM_AMOUNT_EXCEED_INVOICE.name
                            )

                        elif not amount_incomning_is_superior_payment:

                            raise Exception(ErrorMessage.PAYMENT_FULL_AMOUNT.name)

                    elif not invoice_amount_available:

                        raise Exception(ErrorMessage.INVOICE_FULL_AMOUNT.name)

                    elif not payment_amount_available:

                        raise Exception(ErrorMessage.PAYMENT_FULL_AMOUNT.name)
                
                
                invoice_amount_available, amount_to_relate_invoice = (
                        verify_result_invoice(data,relationship_payment_invoice, data.invoices_list[0].invoice_id)
                    )

                relationship_payment_invoice.update_only_invoice(data, invoice_amount_available)
                relationship_payment_invoice.store_data()

                return Ok({"status": OkMessage.SUCCESSFULL_OPERATION.name})
        except Exception as e:

            relationship_payment_invoice.apply_rollback()
            return Err(f"{e}")


def verify_incoming_amount(data, invoice,incoming_amount: str, amount_to_relate_invoice: str, amount_to_relate_payment: str):
    
    if data.exist_exchange_rate:
        amount_incomning_allow_invoice = (
            True if float(incoming_amount) <= float(amount_to_relate_invoice) else False
        )
        amount_incomning_is_superior_payment = (
            True if  float(calc_exchange_rate(data.conversion_operator,incoming_amount, invoice.exchange_rate )) <= float(amount_to_relate_payment)  else False
        )

        
    else:
        amount_incomning_allow_invoice = (
            True if round(float(incoming_amount),6) <= round(float(amount_to_relate_invoice),6) else False
        )
        amount_incomning_is_superior_payment = (
            True if round(float(incoming_amount),6) <= round(float(amount_to_relate_payment),6) else False
        )

    return amount_incomning_allow_invoice, amount_incomning_is_superior_payment

def verify_incoming_amount_in_payments(data, invoice,incoming_amount: str, amount_to_relate_invoice: str, amount_to_relate_payment: str):
    
    if data.exist_exchange_rate:
        
        amount_incomning_allow_invoice = (
            True if float(calc_exchange_rate_in_payments(data.conversion_operator,incoming_amount, invoice.exchange_rate )) <= float(amount_to_relate_invoice) else False
        )
        amount_incomning_is_superior_payment = (
            True if  float(incoming_amount) <= float(amount_to_relate_payment)  else False
        )

        
    else:
        amount_incomning_allow_invoice = (
            True if round(float(incoming_amount),6) <= round(float(amount_to_relate_invoice),6) else False
        )
        amount_incomning_is_superior_payment = (
            True if round(float(incoming_amount),6) <= round(float(amount_to_relate_payment),6) else False
        )

    return amount_incomning_allow_invoice, amount_incomning_is_superior_payment

def verify_result_invoice_backup(data,invoice, relationship_payment_invoice, invoice_id):

    subtotal_invoice, amount_total_invoice = (
                        relationship_payment_invoice.verify_available_invoice(
                            invoice_id
                        )
                    )
    
    if data.exist_exchange_rate:
        subtotal_inv = float(calc_exchange_rate(data.conversion_operator,subtotal_invoice, invoice.exchange_rate )) 


        amount_to_relate_invoice = subtotal_inv - amount_total_invoice

        invoice_amount_available = (False if round(amount_total_invoice, 6) >= round(subtotal_inv,6) else True)

        return invoice_amount_available, amount_to_relate_invoice
        
    else:
        subtotal_inv = float(subtotal_invoice)

        amount_to_relate_invoice = subtotal_inv - amount_total_invoice

        invoice_amount_available = (False if round(amount_total_invoice, 6) >= round(subtotal_inv,6)  else True)

        return invoice_amount_available, amount_to_relate_invoice

def verify_result_invoice(data, relationship_payment_invoice, invoice_id):
    payment_amount_available= True

    subtotal_invoice, amount_total_invoice = (
                        relationship_payment_invoice.verify_available_invoice(
                            invoice_id
                        )
                    )
    
    subtotal_invoice = float(subtotal_invoice)
    amount_total_invoice = float(amount_total_invoice)
    
    if data.exist_exchange_rate:
        leftRoundingDifferenceValue = float("-0.5")
        rightRoundingDifferenceValue = float("0.5")
        
        amount_to_relate_payment = round(float(subtotal_invoice - amount_total_invoice),6)
        
        if subtotal_invoice and amount_total_invoice:
            if  amount_to_relate_payment >= leftRoundingDifferenceValue and amount_to_relate_payment <= rightRoundingDifferenceValue:
                payment_amount_available= False
    else:
        leftRoundingDifferenceValue = float("-0.001")
        rightRoundingDifferenceValue = float("0.001")
     
        
        amount_to_relate_payment = round(float(subtotal_invoice - amount_total_invoice),6)
        
        if subtotal_invoice and amount_total_invoice:
            if  amount_to_relate_payment >= leftRoundingDifferenceValue and amount_to_relate_payment <= rightRoundingDifferenceValue:
                payment_amount_available= False
        

    return payment_amount_available, amount_to_relate_payment

def verify_result_payment(data, relationship_payment_invoice, payment_id):
    payment_amount_available= True
    subtotal_payment, amount_total_payment = (
        relationship_payment_invoice.verify_available_payment(
            payment_id
        )
    )
    
    subtotal_payment = float(subtotal_payment)
    
    if data.exist_exchange_rate:
        leftRoundingDifferenceValue = float("-0.5")
        rightRoundingDifferenceValue = float("0.5")
        
        amount_to_relate_payment = round(float(subtotal_payment - amount_total_payment),6)
        
        if subtotal_payment and amount_total_payment:
            if  amount_to_relate_payment >= leftRoundingDifferenceValue and amount_to_relate_payment <= rightRoundingDifferenceValue:
                payment_amount_available= False
    else:
        leftRoundingDifferenceValue = float("-0.001")
        rightRoundingDifferenceValue = float("0.001")
     
        
        amount_to_relate_payment = round(float(subtotal_payment - amount_total_payment),6)
        
        if subtotal_payment and amount_total_payment:
            if  amount_to_relate_payment >= leftRoundingDifferenceValue and amount_to_relate_payment <= rightRoundingDifferenceValue:
                payment_amount_available= False
        

    return payment_amount_available, amount_to_relate_payment

def calc_exchange_rate(conversion_operator, amount_to_relate,exchage_rate ):
    operation_result = 0


    match conversion_operator:
        case "*":
            operation_result = float(amount_to_relate) * float(exchage_rate)
        case "/":
            operation_result =float(amount_to_relate)/ float(exchage_rate)

        case _:
            operation_result = 0
            
    return operation_result

def calc_exchange_rate_in_payments(conversion_operator, amount_to_relate,exchage_rate ):
    operation_result = 0


    match conversion_operator:
        case "*":
            operation_result = float(amount_to_relate) / float(exchage_rate)
        case "/":
            operation_result =float(amount_to_relate) * float(exchage_rate)

        case _:
            operation_result = 0
            
    return operation_result

def verify_result_payment_backup(relationship_payment_invoice, payment_id):
    
    subtotal_payment, amount_total_payment = (
        relationship_payment_invoice.verify_available_payment(
            payment_id
        )
    )
    subtotal_payment = float(subtotal_payment)

    amount_to_relate_payment = subtotal_payment - amount_total_payment

    payment_amount_available = (
        False if round(amount_total_payment,6) >= round(subtotal_payment,6) else True
    )

    return payment_amount_available, amount_to_relate_payment

def formatted_date(date_to_format):

    oldformat = "%d/%m/%Y"
    d_start = datetime.strptime(date_to_format, oldformat)

    return d_start.strftime("%Y-%m-%d")

def cal_exchange_rate_payment(payment, data):
    operation_result = 0
    
    # if (data.exist_exchange_rate and  data.conversion_operator):
    #     match data.conversion_operator:
    #         case "*":
    #             operation_result = float(payment.amount_relate_payment) / float(data.invoices_list[0].exchange_rate)
    #         case "/":
    #             operation_result =float(payment.amount_relate_payment) * float(data.invoices_list[0].exchange_rate)

    #         case _:
    #             operation_result = 0
    
    # else:
    operation_result =  payment.amount_relate_payment
        
    return operation_result

def cal_exchange_rate_invoice(invoice, data):
    operation_result = 0
    
    if (data.exist_exchange_rate and  data.conversion_operator):
        match data.conversion_operator:
            case "*":
                operation_result =float(invoice.amount_relate_invoice) * float(invoice.exchange_rate)
            case "/":
                operation_result =float(invoice.amount_relate_invoice) / float(invoice.exchange_rate)

            case _:
                operation_result = invoice.amount_relate_invoice
    
    else:
        operation_result =  invoice.amount_relate_invoice
        
    return operation_result