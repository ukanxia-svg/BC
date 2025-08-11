import json
import logging
import traceback
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pendulum
from result import Err, Ok
from uuid_extensions import uuid7

from application.actions.custom_action import register_action
from application.actions.notifications.notificactions import (
    get_notification_portal_payments_invoices, get_struct_config_notification,
    send_notification)
from application.actions.promissory_note.promissory_note_action import \
    invoice_promissory_note_notification
from application.events_manager import DOMAIN_EVENTS
from domain.entities.catalogs import cat_payment_invoice
from domain.entities.catalogs.cat_banking_institutions import \
    CatBankingInstitution
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.filter import FilterBilling, UpdateCustomer
from domain.entities.invoice.invoices import Invoices
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment
from domain.entities.promissory_note.invoice_promissory_note import \
    InvoicePromissoryNote
from domain.entities.promissory_note.promissory_notes import \
    PromissoryNote as ePromissoryNote
from domain.repositories.base_repository import BaseRepository
from domain.repositories.catalogs.cat_concept_payment_repository import \
    ConceptPaymentRepository
from domain.repositories.catalogs.cat_formapago_sat_repository import \
    CatFormaPagoRepository
from domain.repositories.catalogs.cat_tax_repository import \
    CatTaxesRepository as CatalogCatTaxesRepository
from domain.repositories.Contract.contract import ContractRepository
from domain.repositories.customer.customer_integration import \
    CustomerIntegrationRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.invoice.invoice_repository import (
    InvoiceBalanceRepository, InvoiceRepository)
from domain.repositories.payments.payments import (
    BankDepositRepository, CatBankingInstitutionRepository, CatTaxesRepository,
    IdentifiedPaymentsRepository, PaymentRepository,
    RelationshipPaymentInvoiceRepository)
from domain.repositories.promissory_note.promissorynotes_repository import (
    InvoicePromissoryNoteRepository, PromissoryNoteRepository)
from domain.utils.constants import (NOTIFICATION_PROMISSORY, SOCIETY_DEFAULT,
                                    TZ, CatConversionType, CatDocumentTypes,
                                    DecimalsLimits, ErrorCode, Subsidiaries)
from domain.utils.data_sanitization_utils import (deep_type_to_string,
                                                  float_to_amount_string)
from domain.utils.replace_to_str import replace_to_str
from domain.utils.response_message import ErrorMessage, OkMessage
from domain.utils.responses import Pagination, ResponseInvoice, ResponsePayment
from domain.utils.rounder import round_up_totals
from domain.utils.serialization import make_serializable
from domain.utils.status_enums import (Facturas, FormaPago, Pagos, PagosCopan,
                                       PromissoryNote, Taxes)
from domain.utils.validations_requests import (
    is_within_amount_range, parse_request_create_payment_invoice,
    parse_request_payment_invoice_list)
from infrastructure.session_manager import SessionManager
from infrastructure.session_transaction import session_transaction
from domain.utils.validatium.src.handle_flag import handle_flag
from domain.utils.constants import Features
from application.actions.payment_supplement.payment_supplement_action import create_payment_supplement
from uuid import UUID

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
            repository = BankDepositRepository(session_manager)
            results = getattr(repository, repository_method)(*args, **kwargs)
            return Ok(results)
    except Exception as e:
        logger.error(f"Error at {action_name} action: {str(e)}")
        return {"error": str(e)}


@register_action("billing-collect.payment-customer.add.in")
def associate_customer_in(information, context):
    filters = UpdateCustomer(**information)
    with SessionManager() as session_manager:
        payment_repository = PaymentRepository(session_manager.session)

        payment = payment_repository.get_payment_id(filters.payment_id)

        data = {
            "associate": filters.associate,
            "payment_id": filters.payment_id,
        }

        if filters.associate:
            tax = CatTaxesRepository(session_manager).get_cat_taxes(filters.cat_tax_id)
            _tax_amount = payment.total_amount * tax.tax_number
            tax_amount = round_up_totals(_tax_amount)
            _subtotal_amount = payment.total_amount - tax_amount
            subtotal_amount = round_up_totals(_subtotal_amount)
            data = {
                "associate": filters.associate,
                "payment_id": filters.payment_id,
                "tax_id": filters.cat_tax_id,
                "tax_amount": Decimal(tax_amount),
                "subtotal_amount": Decimal(subtotal_amount),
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
        data_bank_deposit = BankDeposit(**information)
        data_payment = Payment(**information)

        # Validamos el cliente hijo
        if data_payment.customer_integration_id:
            customer_parent = CustomerIntegrationRepository(
                session_manager
            ).get_customer_integration_by_id(data_payment.customer_integration_id)
            if customer_parent:
                data_payment.customer_id = customer_parent.customer_id
                data_bank_deposit.customer_id = customer_parent.customer_id

        usuario = context["email"]

        subtotal_amount = Decimal(data_payment.subtotal_amount)
        _total_amount = subtotal_amount + Decimal(data_payment.tax_amount)

        tax_amount = 0
        if getattr(data_payment, "cat_tax_id", ""):
            tax = CatTaxesRepository(session_manager).get_cat_taxes(
                data_payment.cat_tax_id
            )
            _subtotal_amount = _total_amount / (1 + Decimal(tax.tax_number))
            subtotal_amount = round(_subtotal_amount, 2)

            _tax_amount = _total_amount - Decimal(data_payment.subtotal_amount)
            tax_amount = round(_tax_amount, 2)

        data_payment.total_amount = round(_total_amount, 2)
        data_payment.subtotal_amount = round(subtotal_amount, 2)
        data_payment.tax_amount = tax_amount
        data_payment.balance = data_payment.total_amount

        data_payment.object_status_id = Pagos.CREADO_COPAN.value
        subsidiary_id = context["subsidiary"] or Subsidiaries.NACIONAL.value
        data_payment.subsidiary_id = (
            getattr(data_payment, "subsidiary_id", None) or subsidiary_id
        )
        data_payment.created_by = usuario
        data_payment.updated_by = usuario
        data_payment.created_at = pendulum.now(tz=TZ)
        data_payment.updated_at = pendulum.now(tz=TZ)

        data_bank_deposit.total_amount = round(_total_amount, 2)
        data_bank_deposit.concept = data_payment.description
        data_bank_deposit.bank_deposit_date = datetime.strptime(
            (data_payment.payment_date + "00"), "%Y-%m-%dT%H:%M:%S.%f%z"
        )
        data_bank_deposit.object_status_id = (
            Pagos.ASOCIADO_COPAN.value
            if getattr(data_payment, "customer_id", "")
            else PagosCopan.NO_ASOCIADO.value
        )
        data_bank_deposit.subsidiary_id = data_payment.subsidiary_id
        data_bank_deposit.exchange_type = "1"
        data_bank_deposit.created_by = usuario
        data_bank_deposit.updated_by = usuario
        data_bank_deposit.created_at = pendulum.now(tz=TZ)
        data_bank_deposit.updated_at = pendulum.now(tz=TZ)

        bank_deposit_repository = BankDepositRepository(session_manager)

        exist_bank_deposit = bank_deposit_repository.validate_bank_deposit_exist(
            data_bank_deposit
        )

        if exist_bank_deposit != []:
            return Err(
                f"Payment_with_reference_{exist_bank_deposit[0].reference_bankfeed}_and_station_{exist_bank_deposit[0].name}_already_exists_in_year_{str(exist_bank_deposit[0].year)}"
            )

        logger.info(f"bank_deposit: {data_bank_deposit}")
        bank_deposit_repository.deposit_add(data_bank_deposit)

        payment_repository = PaymentRepository(session_manager.session)
        payment_repository.payment_add(data_payment)

        try:
            payment_result = payment_repository.get_payment_id(data_payment.payment_id)
            payment_result = fill_domain_payment(payment_result)
            bank_deposit_result = bank_deposit_repository.get_payment_id(
                data_bank_deposit.bank_deposit_id
            )
            bank_deposit_result = fill_domain_bank_deposit(bank_deposit_result)

            result_data = {
                "payment": [payment_result],
                "bank_deposit": bank_deposit_result,
            }

            DOMAIN_EVENTS[context["event"]][0]["data"] = result_data

            return Ok("Payment created")

        except Exception as e:
            logger.error(f"payment_create_in: {e}")
            return Err(ErrorMessage.PAYMENT_NO_FOUND.value)


@register_action("billing-collect.partial-payment.create.in")
def partial_payment_create_in(information, context):
    logger.debug(f"partial_payment_create_in: {information}")
    payments_data = information["payments"]
    payments_dicts = []
    update = {}
    with SessionManager() as session_manager:
        tax_repository = CatTaxesRepository(session_manager)
        payment_repository = PaymentRepository(session_manager.session)
        bank_deposit_repository = BankDepositRepository(session_manager)
        customer_int_repository = CustomerIntegrationRepository(session_manager)
        customer_repo = CustomerRepository(session_manager)

        customer_ids = [
            payment.get("customer_id")
            for payment in payments_data
            if payment.get("customer_id")
        ]

        if len(customer_ids) > 1:
            rfc_validation = validate_customer_with_rfc(customer_ids, customer_repo)
            logger.debug(f"rfc_validation: {rfc_validation}")

            if isinstance(rfc_validation, Err):
                return rfc_validation

        first_payment_info = payments_data[0]
        payment_id = first_payment_info.get("payment_id")

        bank_deposit_id = payment_repository.get_validate_bank_deposit(payment_id)
        logger.debug(f"bank_deposit_id: {bank_deposit_id}")

        bank_deposit = bank_deposit_repository.get_payment_id(bank_deposit_id)
        logger.debug(f"bank_deposit: {bank_deposit}")

        bank_deposit.object_status_id = PagosCopan.ASOCIADO.value

        if len(payments_data) == 1:
            if payments_data[0].get("customer_integration_id"):
                bank_deposit.customer_integration_id = payments_data[0].get(
                    "customer_integration_id"
                )
                customer_integration = (
                    customer_int_repository.get_customer_integration_by_id(
                        payments_data[0].get("customer_integration_id")
                    )
                )
                logger.debug(f"customer_integration: {customer_integration}")

                if customer_integration:
                    bank_deposit.customer_id = customer_integration.customer_id

        for payment_info in payments_data:
            if "payment_id" in payment_info and len(payment_info) == 1:
                update_data = {"object_status_id": Pagos.CANCELADO_COPAN.value}
                update = {payment_info["payment_id"]: update_data}
                continue

            if payment_info.get("customer_integration_id"):
                customer_integration = (
                    customer_int_repository.get_customer_integration_by_id(
                        payments_data[0].get("customer_integration_id")
                    )
                )
                logger.debug(f"customer_integration: {customer_integration}")

                if customer_integration:
                    payment_info["customer_id"] = customer_integration.customer_id

            tax = tax_repository.get_cat_taxes(payment_info.get("cat_tax_id"))
            logger.debug(f"tax: {tax}")
            _subtotal_amount = Decimal(payment_info.get("total_amount")) / (
                1 + Decimal(tax.tax_number)
            )
            subtotal_amount = round(_subtotal_amount, 2)
            _tax_amount = Decimal(payment_info.get("total_amount")) - subtotal_amount
            tax_amount = round(_tax_amount, 2)

            payment_dict = payment_info.copy()
            payment_dict.update(
                {
                    "bank_deposit_id": bank_deposit_id,
                    "subtotal_amount": subtotal_amount,
                    "tax_amount": tax_amount,
                    "subsidiary_id": Subsidiaries.NACIONAL.value,
                    "object_status_id": Pagos.SIN_APLICAR_COPAN.value,
                    "created_by": context["email"],
                    "cat_formapago_sat_id": (
                        payment_dict.get("cat_formapago_sat_id")
                        if payment_dict.get("cat_formapago_sat_id")
                        else FormaPago.POR_DEFINIR.value
                    ),
                }
            )

            payments_dicts.append(payment_dict)
            logger.debug(f"payment_dict: {payment_dict}")

        if len(payments_data) == 1 and len(payment_info) != 1:
            payment_result = payment_repository.get_payment_id(
                payment_dict.get("payment_id")
            )

            if not payment_result:
                return Err(ErrorMessage.PAYMENT_NO_FOUND.value)

            for field, value in payment_dict.items():
                setattr(payment_result, field, value)
            payment_result.updated_at = pendulum.now(TZ)
            payment_repository.update_payment(payment_result)
            logger.debug(f"update payment: {payment_result}")
        else:
            payment_repository.bulk_insert_partials(payments_dicts)
            logger.debug(f"bulk_insert_partials: {payments_dicts}")

        payment_repository.update_payment_object_status(update)
        logger.debug(f"update payment object status: {update}")
        bank_deposit_repository.deposit_add(bank_deposit)
        logger.debug(f"bank_deposit add: {bank_deposit}")

    try:
        with SessionManager() as session_manager:
            payment_repository = PaymentRepository(session_manager.session)
            bank_deposit_repository = BankDepositRepository(session_manager)
            payments = []
            for item in payments_dicts:
                payment_result = payment_repository.get_payment_id(
                    item.get("payment_id")
                )
                payment_result = fill_domain_payment(payment_result)
                payments.append(payment_result)
            logger.debug(f"payments: {payments}")

            bank_deposit_result = bank_deposit_repository.get_payment_id(
                bank_deposit_id
            )

            bank_deposit_result = fill_domain_bank_deposit(bank_deposit_result)
            logger.debug(f"bank_deposit_result: {bank_deposit_result}")

            data_domain = {
                "payment": payments,
                "bank_deposit": bank_deposit_result,
            }

            DOMAIN_EVENTS[context["event"]][0]["data"] = data_domain
            logger.debug(f"DOMAIN_EVENTS: {DOMAIN_EVENTS[context['event']]}")
            return Ok("Partial created")

    except Exception as e:
        logger.error(f"partial_payment_create_in: {e}")
        return Err(ErrorMessage.PAYMENT_NO_FOUND.value)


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


@register_action("billing-collect.payment.list.in")
@session_transaction
def get_payment_list(filters, context):
    try:
        session = context.get("session")

        filters["company_ids"] = [c_id for c_id in filters.get("company_ids", [])]
        filters["customers_ids"] = [c_id for c_id in filters.get("customers_ids", [])]
        filters["customer_integration_ids"] = [
            c_id for c_id in filters.get("customer_integration_ids", [])
        ]

        filters_billing = FilterBilling(**filters)

        payments = PaymentRepository(session).get_payment_list(filters_billing)

        if not payments:
            return Ok([])
        return Ok(payments)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.payment.debug.in")
def debug_payment(payment_info, context):
    with SessionManager() as session_manager:
        payment_id = payment_info.get("payment_id")
        exist_payment = PaymentRepository(session_manager.session).get_payment_id(payment_id)
        if not exist_payment:
            logger.info(f"Did not find any payment with id {payment_id}")
            return Err(ErrorCode.INVALID_DATA)

        has_invoices = PaymentRepository(
            session_manager.session
        ).exist_payment_invoice_relationship(payment_id)

        if has_invoices:
            logger.debug(f"Payment with id {payment_id} has invoices associated")
            return Err(f"Unexpected error: Payment has invoices")

        exist_payment.object_status_id = PagosCopan.CANCELADO.value
        exist_payment.updated_by = context["email"]
        exist_payment.updated_at = pendulum.now(TZ)

        PaymentRepository(session_manager.session).update_payment(exist_payment)

        payment_result = PaymentRepository(session_manager.session).get_payment_id(
            payment_id
        )

        bank_deposit_result = BankDepositRepository(session_manager).get_payment_id(
            payment_result.bank_deposit_id
        )

        bank_deposit_result.object_status_id = PagosCopan.CANCELADO.value
        bank_deposit_result.updated_by = context["email"]
        BankDepositRepository(session_manager).deposit_add(bank_deposit_result)

        try:
            payment_result = fill_domain_payment(exist_payment)

            DOMAIN_EVENTS[context["event"]][0]["data"] = payment_result

            return Ok("Debug created")

        except Exception as e:
            logger.error(f"debug_payment: {e}")
            return Err(ErrorMessage.PAYMENT_NO_FOUND.value)

@register_action("billing-collect.payment.disassociate.in")
def disassociate_payment(payment_info, context):
    logger.debug(
        f"Mensaje de Debug: Iniciando disassociate_payment con data: {payment_info}"
    )

    with SessionManager() as session_manager:
        session = session_manager.session
        payment_repository = PaymentRepository(session)
        bank_deposit_repository = BankDepositRepository(session_manager)
        payment_dict = payment_info.copy()
        payment_dict.update(
            {
                "customer_id": None,
                "subtotal_amount": 0,
                "cat_tax_id": None,
                "tax_amount": 0,
                "object_status_id": Pagos.CREADO_COPAN.value,
                "customer_integration_id": None,
            }
        )

        payment_result = payment_repository.get_payment_id(
            payment_dict.get("payment_id")
        )

        if not payment_result:
            logger.warning(
                "Mensaje de Advertencia: No se encontró el payment_id proporcionado."
            )
            return Err(ErrorMessage.PAYMENT_NO_FOUND.value)

        for field, value in payment_dict.items():
            setattr(payment_result, field, value)
        payment_result.updated_at = pendulum.now(TZ)

        logger.debug("Mensaje de Debug: Actualizando datos del payment.")
        payment_repository.update_payment(payment_result)
        logger.info("Mensaje Informativo: Payment actualizado correctamente.")

        bank_deposit = bank_deposit_repository.get_payment_id(
            payment_result.bank_deposit_id
        )

        if bank_deposit:
            bank_deposit.customer_id = None
            bank_deposit.customer_integration_id = None
            bank_deposit.object_status_id = PagosCopan.NO_ASOCIADO.value

            logger.debug("Mensaje de Debug: Actualizando bank_deposit.")
            bank_deposit_repository.deposit_add(bank_deposit)
            logger.info("Mensaje Informativo: Bank deposit actualizado correctamente.")
        else:
            logger.warning(
                "Mensaje de Advertencia: No se encontró bank_deposit relacionado."
            )

        try:

            def normalize_payment_numeric_fields(payment):
                numeric_fields = ["subtotal_amount", "tax_amount"]
                for field in numeric_fields:
                    value = getattr(payment, field, None)
                    if isinstance(value, str):
                        try:
                            setattr(payment, field, float(value))
                        except ValueError:
                            logger.error(
                                f"Mensaje de Error: El campo '{field}' no es convertible a float."
                            )
                            raise ValueError(f"{field} inválido.")

            normalize_payment_numeric_fields(payment_result)

            logger.debug(
                "Mensaje de Debug: Transformando datos de payment y bank_deposit a dominio."
            )
            payment_result = fill_domain_payment(payment_result)
            bank_deposit = fill_domain_bank_deposit(bank_deposit)

            DOMAIN_EVENTS[context["event"]][0]["data"] = {
                "payment": [payment_result],
                "bank_deposit": bank_deposit,
            }

            logger.info(
                "Mensaje Informativo: Evento DOMAIN_EVENTS registrado correctamente."
            )
            return Ok("Debug created")

        except Exception as e:
            logger.critical(
                f"Mensaje Crítico: Fallo grave en disassociate_payment: {e}"
            )
            return Err(ErrorMessage.PAYMENT_NO_FOUND.value)


@register_action("billing-collect.relate-invoices.list.in")
def get_invoices_to_relate(_filterspaymentinvoice, context):
    parsed_invoices = []

    filters_args = parse_request_payment_invoice_list(_filterspaymentinvoice)

    invoices: list[ResponseInvoice] = []

    if isinstance(filters_args, Err):
        return filters_args

    session = SessionManager().session
    with session.begin():
        parsed_companies = []

        invoices_result = RelationshipPaymentInvoiceRepository(
            session
        ).get_invoices_list(filters_args)

        for invoice in invoices_result["invoices"]:

            invoices.append(
                ResponseInvoice(
                    invoice_id=invoice.invoice_id,
                    folio=invoice.folio,
                    amount=invoice.total,
                    amount_related=invoice.amount_related,
                    amount_to_relate=(
                        Decimal(invoice.total) - Decimal(invoice.amount_related)
                        if invoice.amount_related
                        else invoice.total
                    ),
                    tax_id=invoice.tax_id,
                    tax_percentage=invoice.tax_short_name,
                    company_id=invoice.company_id,
                    company_name=invoice.company_name,
                    customer_id=invoice.customer_id,
                    currency_symbol=invoice.currency_symbol,
                    currency_name=invoice.currency_name,
                    currency_id=invoice.currency_id,
                    invoice_status=invoice.invoice_status,
                    object_status_id=invoice.object_status_id,
                    invoice_date=str(invoice.invoice_date),
                    contract_name=invoice.contract_name,
                    # customer_integration_id=invoice.customer_integration_id,
                    short_name=invoice.short_name,
                )
            )

        parsed_invoices = [item.model_dump() for item in invoices]
        parsed_invoices = [replace_to_str(item) for item in parsed_invoices]

        if filters_args.society == SOCIETY_DEFAULT:
            companies = [
                (invoice["company_id"], invoice["company_name"])
                for invoice in parsed_invoices
            ]
            distinct_companies = list(
                {(company_id, company_name) for company_id, company_name in companies}
            )
            parsed_companies = [
                {"company_id": company_id, "company_name": company_name}
                for company_id, company_name in distinct_companies
            ]

        invoices_pagination = Pagination(
            total_records=invoices_result["invoices_total_records"],
            page=filters_args.page,
            per_page=filters_args.per_page,
        )

    return Ok(
        {
            "companies": parsed_companies,
            "invoices": parsed_invoices,
            "pagination": invoices_pagination.model_dump(),
        }
    )


@register_action("billing-collect.relate-payments.list.in")
def get_payments_to_relate(_filterspaymentinvoice, context):
    parsed_payments = []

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
            payments.append(
                ResponsePayment(
                    payment_date=str(payment.payment_date),
                    payment_id=payment.payment_id,
                    company_id=payment.company_id,
                    amount=payment.total_amount,
                    amount_related=payment.amount_related,
                    amount_to_relate=(
                        Decimal(payment.total_amount + payment.financial_expense)
                        - Decimal(payment.amount_related)
                    ),
                    tax_id=payment.tax_id,
                    tax_percentage=payment.tax_short_name,
                    financial_expense=(
                        payment.financial_expense if payment.financial_expense else 0
                    ),
                    retention=payment.retention,
                    currency_symbol=payment.currency_symbol,
                    currency_name=payment.currency_name,
                    type_currency=payment.type_currency,
                    currency_id=payment.currency_id,
                    customer_id=payment.customer_id,
                    sap_reference=payment.reference_bankfeed,
                    bank_account=payment.bank_account,
                    payment_status=payment.payment_status,
                    object_status_id=payment.object_status_id,
                    financial_expense_apply=payment.financial_expense_apply,
                    cat_banking_institution_id=payment.cat_banking_institution_id,
                    cat_banking_name=payment.cat_banking_name,
                    # customer_integration_id=payment.customer_integration_id,
                    short_name=payment.short_name,
                    payment_method=payment.payment_method,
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
def create_relationship_payment_invoice_in(payload_data, context):
    try:
        logger.info(f"Inicia Aplicación Pago-Factura")
        session_manager = SessionManager()
        result = create_relationship_payment_invoice(
            payload_data, context, session_manager
        )
        logger.info(f"# Resultado de la Aplicación: {result}")

        return result

    except Exception as e:
        logger.error(f"Error en la Aplicación Pago Factura: {e}")
        return Err(e)

def create_relationship_payment_invoice(payload_data, context, session_manager):
    domain_events = []
    logger.info(f"# Inicia Aplicación Pago-Factura: {payload_data}")
    data = parse_request_create_payment_invoice(payload_data)

    if isinstance(data, Err):
        return data
    session = session_manager.session
    with session.begin():

        try:
            relationship_payment_invoice = RelationshipPaymentInvoiceRepository(session)
            promissory_note_repository = PromissoryNoteRepository(session)
            relation_invoice_promissory_notes = InvoicePromissoryNoteRepository(session)
            relationship_invoice_balance = InvoiceBalanceRepository(session)
            reports_ids = []
            format_data_invoice_promissory_note = []

            if len(data.invoices_list) >= len(data.payments_list):

                financial_expense = Decimal(data.payments_list[0].financial_expense)

                invoice_len = len(data.invoices_list)

                for Index, invoice in enumerate(data.invoices_list):

                    invoice_amount_available, amount_to_relate_invoice = (
                        verify_result_invoice(
                            data, relationship_payment_invoice, invoice.invoice_id
                        )
                    )

                    payment_amount_available, amount_to_relate_payment = (
                        verify_result_payment(
                            data,
                            relationship_payment_invoice,
                            data.payments_list[0].payment_id,
                        )
                    )

                    if invoice_amount_available and payment_amount_available:

                        (
                            amount_incoming_allow_invoice,
                            amount_incoming_allow_payment,
                        ) = verify_incoming_amount_in_invoices(
                            data,
                            invoice,
                            invoice.amount_relate_invoice,
                            str(amount_to_relate_invoice),
                            str(amount_to_relate_payment),
                        )

                        if (
                            amount_incoming_allow_invoice
                            and amount_incoming_allow_payment
                        ):

                            payment_invoice_model = relationship_payment_invoice.get_relationship_payment_invoice(
                                invoice.invoice_id, data.payments_list[0].payment_id
                            )

                            if len(payment_invoice_model) == 0:

                                amount_related = cal_exchange_rate_invoice(
                                    invoice, data
                                )

                                payment_invoice_row = {
                                    "payment_invoice_id": invoice.payment_invoice_id,
                                    "payment_id": data.payments_list[0].payment_id,
                                    "invoice_id": invoice.invoice_id,
                                    "company_id": data.company_id,
                                    "customer_id": data.customer_id,
                                    "subsidiary_id": data.subsidiary_id,
                                    "payment_date": data.payments_list[0].payment_date,
                                    "amount_total": amount_related,
                                    "cat_conversion_type_id": (
                                        data.conversion_type_id
                                        if data.exist_exchange_rate == True
                                        else CatConversionType.SIN_CAMBIOS.value
                                    ),
                                    "exchange_rate": (
                                        invoice.exchange_rate
                                        if data.exist_exchange_rate == True
                                        else 1
                                    ),
                                    "reference_bankfeed": data.payments_list[
                                        0
                                    ].reference_bankfeed,
                                    "tax_id": (
                                        invoice.tax_id
                                        if invoice.tax_id is not None
                                        else None
                                    ),
                                    "cat_moneda_sat_id": data.currency_id,
                                    "created_by": data.created_by,
                                    "updated_by": data.created_by,
                                    "payment_invoice_relation_date": formatted_date(
                                        data.payment_invoice_relation_date
                                    ),
                                }

                                if payment_invoice_row["tax_id"] is None:
                                    raise Exception(
                                        "El campo tax_id no puede ser None. Se necesita un UUID válido."
                                    )

                                if financial_expense > 0:
                                    payment_invoice_row, financial_expense = (
                                        calc_financial_expense(
                                            payment_invoice_row,
                                            financial_expense,
                                            invoice_len,
                                            CatDocumentTypes.FACTURA.name,
                                            session,
                                        )
                                    )

                                payment_invoice_row = calc_retention(
                                    payment_invoice_row, session
                                )

                                relationship_payment_invoice.create_relationship_payment_invoice(
                                    payment_invoice_row
                                )

                                invoice_repo = InvoiceRepository(
                                    Invoices, session_manager
                                )
                                total_invoice, invoice_amount_applied = (
                                    relationship_payment_invoice.verify_available_invoice(
                                        invoice.invoice_id
                                    )
                                )

                                if (
                                    data.exist_exchange_rate
                                    and data.conversion_operator
                                ):
                                    converted_applied = (
                                        conversion_application_exchange_rate(
                                            Decimal(invoice_amount_applied),
                                            Decimal(invoice.exchange_rate),
                                            data.conversion_operator,
                                        )
                                    )
                                    invoice_balance = round(
                                        Decimal(total_invoice) - converted_applied, 2
                                    )
                                else:
                                    invoice_balance = round(
                                        Decimal(total_invoice)
                                        - Decimal(invoice_amount_applied),
                                        2,
                                    )

                                logger.debug(
                                    f"aplicacion pago-factura: invoice_balance: {invoice_balance}"
                                )
                                invoice_repo.update_balance_column(
                                    invoice.invoice_id, invoice_balance
                                )

                                contracts = (
                                    promissory_note_repository.get_contracts_invoice_id(
                                        invoice.invoice_id
                                    )
                                )

                                reports_ids.append(
                                    {
                                        "payment_invoice_id": payment_invoice_row[
                                            "payment_invoice_id"
                                        ],
                                        "invoice_promissory_note_ids": [],
                                    }
                                )

                                if contracts:
                                    # Actualización del saldo del contrato
                                    try:
                                        contract_balance = ContractRepository(session)
                                        for contract_id in contracts:
                                            contract_balance.update_paid_billing_amount_contract(
                                                {
                                                    "contract_id": contract_id,
                                                    "column": "paid_amount",
                                                    "new_amount": contract_balance.paid_amount_contract(
                                                        contract_id
                                                    ),
                                                    "user": context["email"],
                                                }
                                            )

                                    except Exception as e:
                                        logger.error(f"Update Balance Contract: {e}")
                                        relationship_payment_invoice.apply_rollback()
                                        return Err(
                                            f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}"
                                        )

                                    generated_promissory_notes = (
                                        process_promissory_notes_for_contracts(
                                            contracts,
                                            Decimal(
                                                payment_invoice_row["amount_related"]
                                            ),
                                            invoice,
                                            data,
                                            relation_invoice_promissory_notes,
                                        )
                                    )

                                    for (
                                        promissory_note_data
                                    ) in generated_promissory_notes:

                                        invoice_promissory_note_id = (
                                            promissory_note_data[
                                                "invoice_promissory_note_id"
                                            ]
                                        )
                                        reports_ids[Index][
                                            "invoice_promissory_note_ids"
                                        ].append(invoice_promissory_note_id)

                                        data_promissory_note_invoice = relation_invoice_promissory_notes.get_data_promissory_note_invoice(
                                            invoice_promissory_note_id
                                        )

                                        balance_promissory_notes = relation_invoice_promissory_notes.get_balance_promissory_note_by_date(
                                            data_promissory_note_invoice.promissory_note_id,
                                            data_promissory_note_invoice.promissory_note_created_at,
                                        )

                                        balance = Decimal(
                                            balance_promissory_notes["total_balance"]
                                        ) - (
                                            promissory_note_data["related_amount"]
                                            + Decimal(
                                                balance_promissory_notes[
                                                    "promissory_note_invoice_related"
                                                ][0]
                                            )
                                        )

                                        balance = round(balance, 2)

                                        invoice_promissory_note_data = {
                                            "invoice_promissory_note_id": str(
                                                invoice_promissory_note_id
                                            ),
                                            "contract_short_name": data_promissory_note_invoice.contract_short_name,
                                            "formatted_folio": data_promissory_note_invoice.formatted_folio,
                                            "promissory_note_date": data_promissory_note_invoice.promissory_note_date.isoformat(),
                                            "promissory_note_expiration_date": data_promissory_note_invoice.promissory_note_expiration_date.isoformat(),
                                            "promissory_note_created_by": data_promissory_note_invoice.promissory_note_created_by,
                                            "related_amount": promissory_note_data[
                                                "related_amount"
                                            ],
                                            "promissory_note_amount": Decimal(
                                                data_promissory_note_invoice.promissory_note_amount
                                            ),
                                            "cat_tax_id": promissory_note_data[
                                                "cat_tax_id"
                                            ],
                                            "related_tax_amount": promissory_note_data[
                                                "related_tax_amount"
                                            ],
                                            "invoice_promissory_note_date": promissory_note_data[
                                                "invoice_promissory_note_date"
                                            ],
                                            "invoice_promissory_note_user": promissory_note_data[
                                                "invoice_promissory_note_user"
                                            ],
                                            "exchange_rate_amount": Decimal(
                                                promissory_note_data[
                                                    "exchange_rate_amount"
                                                ]
                                            ),
                                            "balance": balance,
                                            "promissory_note_consecutive": data_promissory_note_invoice.promissory_note_consecutive,
                                        }
                                        format_data_invoice_promissory_note.append(
                                            invoice_promissory_note_data
                                        )

                            else:
                                raise Exception(
                                    ErrorMessage.RELATIONSHIP_ALREADY_EXISTS.name
                                )

                            invoice_amount_available, amount_to_relate_invoice = (
                                verify_result_invoice(
                                    data,
                                    relationship_payment_invoice,
                                    invoice.invoice_id,
                                )
                            )

                            relationship_payment_invoice.update_invoice_status(
                                invoice.invoice_id,
                                data.created_by,
                                invoice_amount_available,
                            )

                        elif not amount_incoming_allow_invoice:
                            raise Exception(
                                ErrorMessage.INCOM_AMOUNT_EXCEED_INVOICE.name
                            )

                        elif not amount_incoming_allow_payment:
                            raise Exception(
                                ErrorMessage.INCOM_AMOUNT_EXCEED_PAYMENT.name
                            )

                    elif not invoice_amount_available:
                        raise Exception(ErrorMessage.INVOICE_FULL_AMOUNT.name)

                    elif not payment_amount_available:
                        raise Exception(ErrorMessage.PAYMENT_FULL_AMOUNT.name)

                payment_amount_available, _ = verify_result_payment(
                    data, relationship_payment_invoice, data.payments_list[0].payment_id
                )

                relationship_payment_invoice.update_only_payment(
                    data, payment_amount_available
                )

                relationship_payment_invoice.Update_GF(data.payments_list)

                total_payment, payment_amount_applied = (
                    relationship_payment_invoice.verify_available_payment(
                        data.payments_list[0].payment_id
                    )
                )

                if data.exist_exchange_rate and data.conversion_operator:
                    converted_applied = conversion_application_exchange_rate(
                        Decimal(payment_amount_applied),
                        Decimal(invoice.exchange_rate),
                        "*" if data.conversion_operator == "/" else "/",
                    )
                    payment_balance = round(
                        Decimal(total_payment) - converted_applied, 2
                    )
                else:
                    payment_balance = round(
                        Decimal(total_payment) - Decimal(payment_amount_applied), 2
                    )

                logger.debug(
                    f"aplicacion pago factura: payment_balance: {payment_balance}"
                )
                payment_repo = PaymentRepository(session)
                payment_repo.update_balance_column(
                    data.payments_list[0].payment_id, payment_balance
                )

                try:

                    payments = [item.payment_id for item in data.payments_list]
                    invoices = [item.invoice_id for item in data.invoices_list]

                    data_payment_invoice = [
                        item.payment_invoice_id for item in data.invoices_list
                    ]

                    payments_applied = relationship_payment_invoice.get_document_by_id(
                        Payment, payments
                    )

                    payments_result = [
                        {
                            "payment_id": item.payment_id,
                            "object_status_id": item.object_status_id,
                        }
                        for item in payments_applied
                    ]
                    invoices_result = [
                        {
                            "invoice_id": item.invoice_id,
                            "object_status_id": item.object_status_id,
                        }
                        for item in relationship_payment_invoice.get_document_by_id(
                            Invoices, invoices
                        )
                    ]

                    relationship_result = (
                        relationship_payment_invoice.get_document_by_id(
                            None, data_payment_invoice
                        )
                    )

                    reports_dict = {
                        report["payment_invoice_id"]: report for report in reports_ids
                    }

                    report_data_final = {
                        "payment_id": payments_applied[0].payment_id,
                        "customer_name": payments_applied[0].name,
                        "customer_short_name": payments_applied[0].short_name,
                        "reference_bankfeed": payments_applied[0].reference_bankfeed,
                        "payment_date": payments_applied[0].payment_date,
                        "subtotal": payments_applied[0].total_amount,
                        "name_subtotal": (
                            f"{float_to_amount_string(payments_applied[0].total_amount)} {payments_applied[0].moneda_short_name}"
                        ),
                        "created_by": payments_applied[0].created_by,
                        "created_at": payments_applied[0].created_at,
                        "name_moneda_sat": payments_applied[0].moneda_short_name,
                        "name_formapago_sat": payments_applied[0].formapago_short_name,
                        "name_bank_institution": payments_applied[0].bank_short_name,
                        "Invoices": [],
                    }

                    promissory_notes_ids = [
                        data_promissory_notes["invoice_promissory_note_id"]
                        for data_promissory_notes in format_data_invoice_promissory_note
                    ]
                    promissory_note_result = []
                    if promissory_notes_ids != []:
                        promissory_notes_ids = list(set(promissory_notes_ids))
                        promissory_note_result = (
                            promissory_note_repository.get_promissory_notes_ids(
                                promissory_notes_ids
                            )
                        )

                    for Index, payment_invoice in enumerate(relationship_result):
                        invoice_id = payment_invoice.invoice_id
                        created_at = payment_invoice.created_at
                        data_invoice = relationship_invoice_balance.get_data_invoice(
                            invoice_id, created_at
                        )

                        report_data_final["Invoices"].append(
                            {
                                "date_invoice": data_invoice[
                                    "date_invoice"
                                ].isoformat(),
                                "formatted_folio": data_invoice["formatted_folio"],
                                "customer_short_name": data_invoice[
                                    "customer_short_name"
                                ],
                                "amount_related": Decimal(
                                    payment_invoice.amount_related
                                ),
                                "iva_invoice": data_invoice["iva_invoice"],
                                "amount_total": Decimal(payment_invoice.amount_total),
                                "financial_expense": Decimal(
                                    payment_invoice.financial_expense
                                ),
                                "invoice_balance": data_invoice["balance"],
                                "invoice_iva_balance": data_invoice["iva_balance"],
                                "subtotal_invoice": Decimal(
                                    data_invoice["subtotal_invoice"]
                                ),
                                "PromissoryNotes": [],
                            }
                        )

                        if str(payment_invoice.payment_invoice_id) in reports_dict:
                            for (
                                data_promissory_notes
                            ) in format_data_invoice_promissory_note:
                                if (
                                    data_promissory_notes["invoice_promissory_note_id"]
                                    in reports_dict[
                                        str(payment_invoice.payment_invoice_id)
                                    ]["invoice_promissory_note_ids"]
                                ):
                                    report_data_final["Invoices"][Index][
                                        "PromissoryNotes"
                                    ].append(data_promissory_notes)

                    data_domain = {
                        "payments": [replace_to_str(item) for item in payments_result],
                        "invoices": [replace_to_str(item) for item in invoices_result],
                        "relationship": [
                            replace_to_str(item.model_dump())
                            for item in relationship_result
                        ],
                        "promissory_notes": [
                            replace_to_str(item.model_dump())
                            for item in promissory_note_result
                        ],
                    }

                    report_data_final = replace_to_str(report_data_final)

                    domain_events.append({
                        "event": "billing-collect.relationship-payment-invoice.created.out",
                        "data":data_domain
                    })

                    # Obtiene la configuración de notificaciones estructuradas según el evento y la sesión actual
                    notifications = get_struct_config_notification(
                        context["event"], session
                    )
                    # Verifica si hay notificaciones configuradas
                    if isinstance(cat_payment_invoice, Ok) and len(cat_payment_invoice.value) > 0:
                        logger.info(notifications)

                        # Evita notificaciones duplicadas por name
                        seen_notification_names = set()

                        # Recorre cada notificación configurada
                        for item_notification in notifications:
                            name = item_notification.get("name")

                            if (
                                name == NOTIFICATION_PROMISSORY
                                and name not in seen_notification_names
                            ):
                                seen_notification_names.add(name)
                                # Ejecuta el proceso de notificación para pagarés
                                invoice_notifications = invoice_promissory_note_notification(
                                    promissory_notes_ids,  # Lista de pagarés asociados
                                    item_notification,  # Configuración específica de la notificación
                                    session,  # Sesión de base de datos
                                    context[
                                        "event"
                                    ],  # Evento actual que disparó la lógica
                                )
                                domain_events.extend(invoice_notifications)
                        
                    DOMAIN_EVENTS[context["event"]] = domain_events

                    relationship_payment_invoice.store_data()

                    logger.info("REP: Before create_payment_supplement")

                    create_payment_supplement(
                        {
                            "customer_id": payload_data.get("customer_id", None),
                            "company_id": payload_data.get("company_id", None),
                            "subsidiary_id": payload_data.get("subsidiary_id", None),
                            "payments": [
                                {
                                    "payment_id": report_data_final.get("payment_id", None),
                                    "invoices_ids": payload_data.get("invoices_list", []),
                                }
                            ]
                        },
                        context
                    )

                    return Ok(
                        {
                            "status": OkMessage.SUCCESSFUL_OPERATION.name,
                            "data_reports": report_data_final,
                        }
                    )
                except Exception as e:
                    logger.error(f"create_relationship_payment_invoice: {e}")

                    return Err(ErrorMessage.PAYMENT_NO_FOUND.value)
            else:

                financial_expense = 0
                for Index, payment in enumerate(data.payments_list):

                    financial_expense = Decimal(payment.financial_expense)

                    invoice_amount_available, amount_to_relate_invoice = (
                        verify_result_invoice(
                            data,
                            relationship_payment_invoice,
                            data.invoices_list[0].invoice_id,
                        )
                    )

                    payment_amount_available, amount_to_relate_payment = (
                        verify_result_payment(
                            data, relationship_payment_invoice, payment.payment_id
                        )
                    )

                    if invoice_amount_available and payment_amount_available:
                        (
                            amount_incoming_allow_invoice,
                            amount_incoming_allow_payment,
                        ) = verify_incoming_amount_in_payments(
                            data,
                            data.invoices_list[0],
                            payment.amount_relate_payment,
                            str(amount_to_relate_invoice),
                            str(amount_to_relate_payment),
                        )

                        if (
                            amount_incoming_allow_invoice
                            and amount_incoming_allow_payment
                        ):

                            payment_invoice_model = relationship_payment_invoice.get_relationship_payment_invoice(
                                data.invoices_list[0].invoice_id, payment.payment_id
                            )

                            if len(payment_invoice_model) == 0:

                                payment_invoice_row = {
                                    "payment_invoice_id": payment.payment_invoice_id,
                                    "payment_id": payment.payment_id,
                                    "company_id": data.company_id,
                                    "customer_id": data.customer_id,
                                    "subsidiary_id": data.subsidiary_id,
                                    "invoice_id": data.invoices_list[0].invoice_id,
                                    "payment_date": payment.payment_date,
                                    "amount_total": payment.amount_relate_payment,
                                    "cat_conversion_type_id": (
                                        data.conversion_type_id
                                        if data.exist_exchange_rate == True
                                        else CatConversionType.SIN_CAMBIOS.value
                                    ),
                                    "exchange_rate": (
                                        data.invoices_list[0].exchange_rate
                                        if data.exist_exchange_rate == True
                                        else 1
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

                                if financial_expense > 0:
                                    payment_invoice_row, financial_expense = (
                                        calc_financial_expense(
                                            payment_invoice_row,
                                            financial_expense,
                                            0,
                                            CatDocumentTypes.PAGO.name,
                                            session,
                                        )
                                    )

                                payment_invoice_row = calc_retention(
                                    payment_invoice_row, session
                                )

                                relationship_payment_invoice.create_relationship_payment_invoice(
                                    payment_invoice_row
                                )

                                total_payment, payment_amount_applied = (
                                    relationship_payment_invoice.verify_available_payment(
                                        payment.payment_id
                                    )
                                )

                                if (
                                    data.exist_exchange_rate
                                    and data.conversion_operator
                                ):
                                    converted_applied = (
                                        conversion_application_exchange_rate(
                                            Decimal(payment_amount_applied),
                                            Decimal(invoice.exchange_rate),
                                            (
                                                "*"
                                                if data.conversion_operator == "/"
                                                else "/"
                                            ),
                                        )
                                    )
                                    payment_balance = round(
                                        Decimal(total_payment) - converted_applied, 2
                                    )
                                else:
                                    payment_balance = round(
                                        Decimal(total_payment)
                                        - Decimal(payment_amount_applied),
                                        2,
                                    )

                                logger.debug(
                                    f" aplicacion pago factura: payment_balance: {payment_balance}"
                                )
                                payment_repo = PaymentRepository(session)
                                payment_repo.update_balance_column(
                                    payment.payment_id, payment_balance
                                )

                                contracts = (
                                    promissory_note_repository.get_contracts_invoice_id(
                                        data.invoices_list[0].invoice_id
                                    )
                                )

                                reports_ids.append(
                                    {
                                        "payment_invoice_id": payment_invoice_row[
                                            "payment_invoice_id"
                                        ],
                                        "invoice_promissory_note_ids": [],
                                    }
                                )

                                if contracts:

                                    # Actualización del saldo del contrato
                                    try:
                                        contract_balance = ContractRepository(session)
                                        for contract_id in contracts:
                                            contract_balance.update_paid_billing_amount_contract(
                                                {
                                                    "contract_id": contract_id,
                                                    "column": "paid_amount",
                                                    "new_amount": contract_balance.paid_amount_contract(
                                                        contract_id
                                                    ),
                                                    "user": context["email"],
                                                }
                                            )

                                    except Exception as e:
                                        logger.error(f"Update Balance Contract: {e}")
                                        relationship_payment_invoice.apply_rollback()
                                        return Err(
                                            f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}"
                                        )

                                    generated_promissory_notes = (
                                        process_promissory_notes_for_contracts(
                                            contracts,
                                            Decimal(
                                                payment_invoice_row["amount_related"]
                                            ),
                                            data.invoices_list[0],
                                            data,
                                            relation_invoice_promissory_notes,
                                        )
                                    )

                                    for (
                                        promissory_note_data
                                    ) in generated_promissory_notes:
                                        invoice_promissory_note_id = (
                                            promissory_note_data[
                                                "invoice_promissory_note_id"
                                            ]
                                        )

                                        reports_ids[Index][
                                            "invoice_promissory_note_ids"
                                        ].append(invoice_promissory_note_id)

                                        data_promissory_note_invoice = relation_invoice_promissory_notes.get_data_promissory_note_invoice(
                                            invoice_promissory_note_id
                                        )

                                        balance_promissory_notes = relation_invoice_promissory_notes.get_balance_promissory_note_by_date(
                                            data_promissory_note_invoice.promissory_note_id,
                                            data_promissory_note_invoice.promissory_note_created_at,
                                        )

                                        related_total = 0

                                        for (
                                            item_promissory
                                        ) in format_data_invoice_promissory_note:
                                            if item_promissory[
                                                "invoice_promissory_note_id"
                                            ] == str(invoice_promissory_note_id):
                                                related_total = +Decimal(
                                                    item_promissory["related_amount"]
                                                )

                                        balance = Decimal(
                                            balance_promissory_notes["total_balance"]
                                        ) - (
                                            promissory_note_data["related_amount"]
                                            + Decimal(
                                                balance_promissory_notes[
                                                    "promissory_note_invoice_related"
                                                ][0]
                                            )
                                            + related_total
                                        )
                                        balance = round(balance, 2)

                                        invoice_promissory_note_data = {
                                            "invoice_promissory_note_id": str(
                                                invoice_promissory_note_id
                                            ),
                                            "contract_short_name": data_promissory_note_invoice.contract_short_name,
                                            "formatted_folio": data_promissory_note_invoice.formatted_folio,
                                            "promissory_note_date": data_promissory_note_invoice.promissory_note_date.isoformat(),
                                            "promissory_note_expiration_date": data_promissory_note_invoice.promissory_note_expiration_date.isoformat(),
                                            "promissory_note_created_by": data_promissory_note_invoice.promissory_note_created_by,
                                            "related_amount": promissory_note_data[
                                                "related_amount"
                                            ],
                                            "promissory_note_amount": Decimal(
                                                data_promissory_note_invoice.promissory_note_amount
                                            ),
                                            "cat_tax_id": promissory_note_data[
                                                "cat_tax_id"
                                            ],
                                            "related_tax_amount": promissory_note_data[
                                                "related_tax_amount"
                                            ],
                                            "invoice_promissory_note_date": promissory_note_data[
                                                "invoice_promissory_note_date"
                                            ],
                                            "invoice_promissory_note_user": promissory_note_data[
                                                "invoice_promissory_note_user"
                                            ],
                                            "exchange_rate_amount": Decimal(
                                                promissory_note_data[
                                                    "exchange_rate_amount"
                                                ]
                                            ),
                                            "balance": balance,
                                            "promissory_note_consecutive": data_promissory_note_invoice.promissory_note_consecutive,
                                            "payment_id": payment_invoice_row[
                                                "payment_id"
                                            ],
                                        }
                                        format_data_invoice_promissory_note.append(
                                            invoice_promissory_note_data
                                        )

                            else:
                                raise Exception(
                                    ErrorMessage.RELATIONSHIP_ALREADY_EXISTS.name
                                )

                            payment_amount_available, amount_to_relate_payment = (
                                verify_result_payment(
                                    data,
                                    relationship_payment_invoice,
                                    payment.payment_id,
                                )
                            )
                            relationship_payment_invoice.update_payment_status(
                                payment.payment_id,
                                data.created_by,
                                payment_amount_available,
                            )

                        elif not amount_incoming_allow_invoice:
                            raise Exception(
                                ErrorMessage.INCOM_AMOUNT_EXCEED_INVOICE.name
                            )

                        elif not amount_incoming_allow_payment:
                            raise Exception(ErrorMessage.PAYMENT_FULL_AMOUNT.name)

                    elif not invoice_amount_available:
                        raise Exception(ErrorMessage.INVOICE_FULL_AMOUNT.name)

                    elif not payment_amount_available:
                        raise Exception(ErrorMessage.PAYMENT_FULL_AMOUNT.name)

                invoice_amount_available, amount_to_relate_invoice = (
                    verify_result_invoice(
                        data,
                        relationship_payment_invoice,
                        data.invoices_list[0].invoice_id,
                    )
                )

                relationship_payment_invoice.update_only_invoice(
                    data, invoice_amount_available
                )

                relationship_payment_invoice.Update_GF(data.payments_list)

                invoice = data.invoices_list[0]
                total_invoice, invoice_amount_applied = (
                    relationship_payment_invoice.verify_available_invoice(
                        invoice.invoice_id
                    )
                )

                if data.exist_exchange_rate and data.conversion_operator:
                    converted_applied = conversion_application_exchange_rate(
                        Decimal(invoice_amount_applied),
                        Decimal(invoice.exchange_rate),
                        data.conversion_operator,
                    )
                    invoice_balance = round(
                        Decimal(total_invoice) - converted_applied, 2
                    )
                else:
                    invoice_balance = round(
                        Decimal(total_invoice) - Decimal(invoice_amount_applied), 2
                    )

                logger.debug(
                    f"aplicacion pago factura: invoice_balance: {invoice_balance}"
                )
                invoice_repo = InvoiceRepository(Invoices, session_manager)
                invoice_repo.update_balance_column(invoice.invoice_id, invoice_balance)

                try:

                    payments = [item.payment_id for item in data.payments_list]
                    invoices = [item.invoice_id for item in data.invoices_list]

                    data_payment_invoice = [
                        item.payment_invoice_id for item in data.payments_list
                    ]

                    payments_applied = relationship_payment_invoice.get_document_by_id(
                        Payment, payments
                    )

                    payments_result = [
                        {
                            "payment_id": item.payment_id,
                            "object_status_id": item.object_status_id,
                        }
                        for item in payments_applied
                    ]

                    invoices_result = [
                        {
                            "invoice_id": item.invoice_id,
                            "object_status_id": item.object_status_id,
                        }
                        for item in relationship_payment_invoice.get_document_by_id(
                            Invoices, invoices
                        )
                    ]

                    relationship_result = (
                        relationship_payment_invoice.get_document_by_id(
                            None, data_payment_invoice
                        )
                    )

                    mail = context["email"]

                    promissory_notes_ids = [
                        data_promissory_notes["invoice_promissory_note_id"]
                        for data_promissory_notes in format_data_invoice_promissory_note
                    ]
                    promissory_note_result = []
                    if promissory_notes_ids != []:
                        promissory_notes_ids = list(set(promissory_notes_ids))
                        promissory_note_result = (
                            promissory_note_repository.get_promissory_notes_ids(
                                promissory_notes_ids
                            )
                        )

                    reports_dict = {
                        report["payment_invoice_id"]: report for report in reports_ids
                    }

                    report_data_final = []

                    for index_applied, payment_item in enumerate(payments_applied):
                        report_data_final.append(
                            {
                                "payment_id": payment_item.payment_id,
                                "customer_name": payment_item.name,
                                "customer_short_name": payment_item.short_name,
                                "reference_bankfeed": payment_item.reference_bankfeed,
                                "payment_date": payment_item.payment_date,
                                "subtotal": payment_item.total_amount,
                                "name_subtotal": (
                                    f"{float_to_amount_string(payment_item.total_amount)} {payment_item.moneda_short_name}"
                                ),
                                "created_by": payment_item.created_by,
                                "created_at": payment_item.created_at,
                                "name_moneda_sat": payment_item.moneda_short_name,
                                "name_formapago_sat": payment_item.formapago_short_name,
                                "name_bank_institution": payment_item.bank_short_name,
                                "Invoices": [],
                            }
                        )

                        for Index, payment_invoice in enumerate(relationship_result):
                            invoice_id = payment_invoice.invoice_id
                            created_at = payment_invoice.created_at
                            data_invoice = (
                                relationship_invoice_balance.get_data_invoice(
                                    invoice_id, created_at
                                )
                            )

                            if payment_invoice.payment_id == payment_item.payment_id:
                                report_data_final[index_applied]["Invoices"].append(
                                    {
                                        "date_invoice": data_invoice[
                                            "date_invoice"
                                        ].isoformat(),
                                        "formatted_folio": data_invoice[
                                            "formatted_folio"
                                        ],
                                        "customer_short_name": data_invoice[
                                            "customer_short_name"
                                        ],
                                        "amount_related": Decimal(
                                            payment_invoice.amount_related
                                        ),
                                        "iva_invoice": data_invoice["iva_invoice"],
                                        "amount_total": Decimal(
                                            payment_invoice.amount_total
                                        ),
                                        "financial_expense": Decimal(
                                            payment_invoice.financial_expense
                                        ),
                                        "invoice_balance": data_invoice["balance"],
                                        "invoice_iva_balance": data_invoice[
                                            "iva_balance"
                                        ],
                                        "subtotal_invoice": Decimal(
                                            data_invoice["subtotal_invoice"]
                                        ),
                                        "PromissoryNotes": [],
                                    }
                                )

                                for (
                                    data_promissory_notes
                                ) in format_data_invoice_promissory_note:
                                    if str(
                                        payment_invoice.payment_id
                                    ) == data_promissory_notes.get("payment_id"):
                                        del data_promissory_notes["payment_id"]
                                        report_data_final[index_applied]["Invoices"][0][
                                            "PromissoryNotes"
                                        ].append(data_promissory_notes)

                    data_domain = {
                        "payments": [replace_to_str(item) for item in payments_result],
                        "invoices": [replace_to_str(item) for item in invoices_result],
                        "relationship": [
                            replace_to_str(item.model_dump())
                            for item in relationship_result
                        ],
                        "promissory_notes": [
                            replace_to_str(item.model_dump())
                            for item in promissory_note_result
                        ],
                    }

                    domain_events.append({
                        "event": "billing-collect.relationship-payment-invoice.created.out",
                        "data":data_domain
                    })

                    report_data_final = replace_to_str(report_data_final)

                    notifications = get_struct_config_notification(
                        context["event"], session
                    )
                    if len(notifications) > 0:
                        logger.info(notifications)
                        for item_notification in notifications:
                            if item_notification.get("name") == NOTIFICATION_PROMISSORY:
                                invoice_notifications = invoice_promissory_note_notification(
                                    promissory_notes_ids,
                                    item_notification,
                                    session,
                                    context["event"],
                                )
                                domain_events.extend(invoice_notifications)
                    
                    DOMAIN_EVENTS[context["event"]] = domain_events

                    logger.debug("Numero de eventos enviados: ", str(len(domain_events)))

                    relationship_payment_invoice.store_data()

                    return Ok(
                        {
                            "status": OkMessage.SUCCESSFUL_OPERATION.name,
                            "data_reports": report_data_final,
                        }
                    )
                except Exception as e:
                    logger.error(f"create_relationship_payment_invoice: {e}")
                    return Err(ErrorMessage.PAYMENT_NO_FOUND.value)

        except Exception as e:
            logger.error(f"# Error Aplicación Pago-Factura: {e}")
            relationship_payment_invoice.apply_rollback()
            return Err(f"{e}")

def conversion_application_exchange_rate(valor, tipo_cambio, operador):
    if operador == "/":
        return valor / tipo_cambio
    elif operador == "*":
        return valor * tipo_cambio
    else:
        return valor


def process_promissory_notes_for_contracts(
    contracts, amount_related, invoice, data, relationship_payment_invoice
):
    generated_data = []

    for contract in contracts:

        promissory_notes = relationship_payment_invoice.promissory_note_list_by_contract_customer_company(
            contract_id=contract,
            customer_id=data.customer_id,
            company_id=data.company_id,
        )

        new_amount_related = amount_related

        for promissory_note in promissory_notes:

            amount_related_finaly = new_amount_related

            if new_amount_related == 0:
                return generated_data

            balance = round(Decimal(promissory_note.get("balance")), 2)

            if balance == 0:
                continue

            if Decimal(amount_related_finaly) > balance:
                amount_related_finaly = balance
            elif Decimal(amount_related_finaly) < balance:
                amount_related_finaly = Decimal(amount_related_finaly)

            related_tax_amount = round(
                (
                    amount_related_finaly
                    * Decimal(promissory_note.get("tax_percentage", 0))
                    / 100
                ),
                2,
            )

            if amount_related_finaly == 0 or related_tax_amount == 0:
                continue

            exist_promissory_note_invoice = (
                relationship_payment_invoice.exist_promissory_note_invoice(
                    contract,
                    invoice.invoice_id,
                    promissory_note.get("promissory_note_id"),
                )
            )

            if exist_promissory_note_invoice:
                exist_promissory_note_invoice.related_amount = (
                    Decimal(exist_promissory_note_invoice.related_amount)
                    + amount_related_finaly
                )
                exist_promissory_note_invoice.related_amount = round(
                    exist_promissory_note_invoice.related_amount, 2
                )
                exist_promissory_note_invoice.related_tax_amount = Decimal(
                    exist_promissory_note_invoice.related_tax_amount
                ) + (related_tax_amount)
                exist_promissory_note_invoice.related_tax_amount = round(
                    exist_promissory_note_invoice.related_tax_amount, 2
                )
                generated_data.append(
                    {
                        "invoice_promissory_note_id": exist_promissory_note_invoice.invoice_promissory_note_id,
                        "invoice_id": exist_promissory_note_invoice.invoice_id,
                        "promissory_note_id": exist_promissory_note_invoice.promissory_note_id,
                        "contract_id": exist_promissory_note_invoice.contract_id,
                        "related_amount": round(
                            exist_promissory_note_invoice.related_amount, 2
                        ),
                        "cat_tax_id": exist_promissory_note_invoice.cat_tax_id,
                        "related_tax_amount": exist_promissory_note_invoice.related_tax_amount,
                        "invoice_promissory_note_date": exist_promissory_note_invoice.invoice_promissory_note_date,
                        "invoice_promissory_note_user": exist_promissory_note_invoice.invoice_promissory_note_user,
                        "exchange_rate_amount": exist_promissory_note_invoice.exchange_rate_amount,
                        "updated_by": data.created_by,
                    }
                )

                invoice_promissory_note_data = exist_promissory_note_invoice

            else:

                related_invoice_promissory_note_date = datetime.strptime(
                    data.payment_invoice_relation_date, "%d/%m/%Y"
                ).strftime("%Y-%m-%d")

                exist_promissory_note_invoice = {
                    "invoice_promissory_note_id": str(uuid7()),
                    "invoice_id": invoice.invoice_id,
                    "promissory_note_id": promissory_note.get("promissory_note_id"),
                    "contract_id": contract,
                    "related_amount": round(amount_related_finaly, 2),
                    "cat_tax_id": invoice.tax_id,
                    "related_tax_amount": related_tax_amount,
                    "invoice_promissory_note_date": related_invoice_promissory_note_date,
                    "invoice_promissory_note_user": data.created_by,
                    "exchange_rate_amount": invoice.exchange_rate,
                    "created_by": data.created_by,
                }

                generated_data.append(exist_promissory_note_invoice)

                invoice_promissory_note_data = InvoicePromissoryNote(
                    **exist_promissory_note_invoice
                )

            relationship_payment_invoice.insert_invoice_promissory_notes(
                invoice_promissory_note_data
            )

            new_balance = balance - amount_related_finaly

            object_status_id = PromissoryNote.PARCIALMENTE.value

            if new_balance == 0:
                object_status_id = PromissoryNote.TOTALMENTE.value

            relationship_payment_invoice.update_promissory_notes_object_status(
                promissory_note.get("promissory_note_id"), object_status_id
            )

            new_amount_related_finaly = (
                Decimal(new_amount_related) - amount_related_finaly
            )

            new_amount_related = new_amount_related_finaly

            if new_amount_related == 0:
                return generated_data

    return generated_data


def verify_incoming_amount_in_invoices(
    data,
    invoice,
    incoming_amount: str,
    amount_to_relate_invoice: str,
    amount_to_relate_payment: str,
):
    amount_incoming_allow_invoice = False
    amount_incoming_allow_payment = False
    amount_to_relate_invoice = Decimal(amount_to_relate_invoice)
    amount_to_relate_payment = Decimal(amount_to_relate_payment)
    incoming_amount = Decimal(incoming_amount)
    if data.exist_exchange_rate:

        amount_to_relate_invoice += (
            DecimalsLimits.RIGHT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE.value
        )

        if incoming_amount <= amount_to_relate_invoice:
            amount_incoming_allow_invoice = True

        exchange_rate_calc = Decimal(
            calc_exchange_rate(
                data.conversion_operator, incoming_amount, invoice.exchange_rate
            )
        )
        amount_to_relate_payment += (
            DecimalsLimits.RIGHT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE.value
        )

        if exchange_rate_calc <= amount_to_relate_payment:
            amount_incoming_allow_payment = True

    else:
        amount_to_relate_invoice += DecimalsLimits.RIGHT_LIMIT_ALLOWED.value

        if incoming_amount <= amount_to_relate_invoice:
            amount_incoming_allow_invoice = True

        amount_to_relate_payment += DecimalsLimits.RIGHT_LIMIT_ALLOWED.value

        if incoming_amount <= amount_to_relate_payment:
            amount_incoming_allow_payment = True

    return amount_incoming_allow_invoice, amount_incoming_allow_payment


def verify_incoming_amount_in_payments(
    data,
    invoice,
    incoming_amount: str,
    amount_to_relate_invoice: str,
    amount_to_relate_payment: str,
):
    amount_incoming_allow_invoice = False
    amount_incoming_allow_payment = False
    amount_to_relate_invoice = Decimal(amount_to_relate_invoice)
    amount_to_relate_payment = Decimal(amount_to_relate_payment)
    incoming_amount = Decimal(incoming_amount)

    if data.exist_exchange_rate:

        exchange_rate_calc = Decimal(
            calc_exchange_rate_in_payments(
                data.conversion_operator, incoming_amount, invoice.exchange_rate
            )
        )
        amount_to_relate_invoice += (
            DecimalsLimits.RIGHT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE.value
        )

        if exchange_rate_calc <= amount_to_relate_invoice:
            amount_incoming_allow_payment = True

        amount_to_relate_payment += (
            DecimalsLimits.RIGHT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE.value
        )

        if incoming_amount <= amount_to_relate_payment:
            amount_incoming_allow_invoice = True

    else:
        amount_to_relate_invoice += DecimalsLimits.RIGHT_LIMIT_ALLOWED.value

        if incoming_amount <= amount_to_relate_invoice:
            amount_incoming_allow_invoice = True

        amount_to_relate_payment += DecimalsLimits.RIGHT_LIMIT_ALLOWED.value

        if incoming_amount <= amount_to_relate_payment:
            amount_incoming_allow_payment = True

    return amount_incoming_allow_invoice, amount_incoming_allow_payment


def verify_result_invoice(data, relationship_payment_invoice, invoice_id):
    payment_amount_available = True

    total_invoice, related_amount_invoice = (
        relationship_payment_invoice.verify_available_invoice(invoice_id)
    )

    total_invoice = Decimal(total_invoice)
    related_amount_invoice = Decimal(related_amount_invoice)

    if data.exist_exchange_rate:

        amount_to_relate_payment = round(
            Decimal(total_invoice - related_amount_invoice), 2
        )

        if total_invoice and related_amount_invoice:
            if (
                amount_to_relate_payment
                >= DecimalsLimits.LEFT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE.value
                and amount_to_relate_payment
                <= DecimalsLimits.RIGHT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE.value
            ):
                payment_amount_available = False
    else:

        amount_to_relate_payment = round(
            Decimal(total_invoice - related_amount_invoice), 2
        )

        if total_invoice and related_amount_invoice:
            if (
                amount_to_relate_payment >= DecimalsLimits.LEFT_LIMIT_ALLOWED.value
                and amount_to_relate_payment <= DecimalsLimits.RIGHT_LIMIT_ALLOWED.value
            ):
                payment_amount_available = False

    return payment_amount_available, amount_to_relate_payment


def verify_result_payment(data, relationship_payment_invoice, payment_id):
    payment_amount_available = True
    total_payment, amount_related_payment = (
        relationship_payment_invoice.verify_available_payment(payment_id)
    )

    total_payment = Decimal(total_payment)

    if data.exist_exchange_rate:

        amount_to_relate_payment = round(
            Decimal(total_payment - amount_related_payment), 2
        )

        if total_payment and amount_related_payment:
            if (
                amount_to_relate_payment
                >= DecimalsLimits.LEFT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE.value
                and amount_to_relate_payment
                <= DecimalsLimits.RIGHT_LIMIT_ALLOWED_FOR_EXCHANGE_RATE.value
            ):
                payment_amount_available = False
    else:

        amount_to_relate_payment = round(
            Decimal(total_payment - amount_related_payment), 2
        )

        if total_payment and amount_related_payment:
            if (
                amount_to_relate_payment >= DecimalsLimits.LEFT_LIMIT_ALLOWED.value
                and amount_to_relate_payment <= DecimalsLimits.RIGHT_LIMIT_ALLOWED.value
            ):
                payment_amount_available = False

    return payment_amount_available, amount_to_relate_payment


def calc_exchange_rate(conversion_operator, amount_to_relate, exchage_rate):
    operation_result = 0

    match conversion_operator:
        case "*":
            operation_result = Decimal(amount_to_relate) * Decimal(exchage_rate)
        case "/":
            operation_result = Decimal(amount_to_relate) / Decimal(exchage_rate)

        case _:
            operation_result = 0

    return operation_result


def calc_exchange_rate_in_payments(conversion_operator, amount_to_relate, exchage_rate):
    operation_result = 0

    match conversion_operator:
        case "*":
            operation_result = Decimal(amount_to_relate) / Decimal(exchage_rate)
        case "/":
            operation_result = Decimal(amount_to_relate) * Decimal(exchage_rate)

        case _:
            operation_result = 0

    return operation_result


def formatted_date(date_to_format):

    oldformat = "%d/%m/%Y"
    d_start = datetime.strptime(date_to_format, oldformat)

    return d_start.strftime("%Y-%m-%d")


def cal_exchange_rate_invoice(invoice, data):
    operation_result = 0

    if data.exist_exchange_rate and data.conversion_operator:
        match data.conversion_operator:
            case "*":
                operation_result = Decimal(invoice.amount_relate_invoice) * Decimal(
                    invoice.exchange_rate
                )
            case "/":
                operation_result = Decimal(invoice.amount_relate_invoice) / Decimal(
                    invoice.exchange_rate
                )
            case _:
                operation_result = Decimal(invoice.amount_relate_invoice)
    else:
        operation_result = Decimal(invoice.amount_relate_invoice)

    return round(operation_result, 2)


def calc_invoice_balance(session, invoice_id):

    balance, total_invoice = InvoiceBalanceRepository(session).calc_invoice_balance(
        invoice_id
    )

    return balance, total_invoice


def update_object_status(session, model, document_id, object_status_id):

    if model == Payment:
        document = BaseRepository(model, session).get_by_id(document_id, "payment_id")
        document.financial_expense_apply = False
    else:
        document = BaseRepository(model, session).get_by_id(document_id, "invoice_id")

    document.object_status_id = object_status_id

    BaseRepository(model, session).add(document)


def calc_payment_balance(session, payment_id):

    balance = RelationshipPaymentInvoiceRepository(
        session
    ).get_relationship_payment_payment_id(payment_id)

    balance = round(balance, 2) if balance else 0

    return balance


@register_action("billing-collect.payment-invoice.disapply.in")
def delete_relationship_payment_invoice(data, context):

    payment_invoices = data["payment_invoice"]
    subsidiary_id = data["subsidiary_id"]
    payment_id = data["payment_id"]
    object_status_id = PromissoryNote.PARCIALMENTE.value
    contracts = []
    try:
        session_manager = SessionManager()
        session = session_manager.session
        with session.begin():
            invoices_ids = []
            promissory_notes_result = []
            relationship_result = []

            for payment_invoice_id in payment_invoices:
                payment_invoice_result = RelationshipPaymentInvoiceRepository(
                    session
                ).get_relationship_payment_invoice_id(payment_invoice_id)

                if (
                    RelationshipPaymentInvoiceRepository(
                        session
                    ).validate_PaymentReceipt(
                        payment_id, payment_invoice_result.invoice_id
                    )
                    == False
                ):
                    logger.error(
                        f" delete_relationship_payment_invoice: { ErrorMessage.EXIST_PAYMENT_RECEIPT.value}"
                    )
                    return Err(ErrorMessage.EXIST_PAYMENT_RECEIPT.value)

                if payment_invoice_result.contract_id:
                    contracts.append(payment_invoice_result.contract_id)
                    invoice_promissory_note = InvoicePromissoryNoteRepository(
                        session
                    ).get_invoice_promissory_note(payment_invoice_result.invoice_id)
                    
                    if invoice_promissory_note:
                        promissory_note_ids = set()
                        amount_related = payment_invoice_result.amount_related
                        for item in invoice_promissory_note:
                            promissory_note_ids.add(item.promissory_note_id)
                            if (amount_related == item.related_amount):
                                InvoicePromissoryNoteRepository(session).promissory_note_delete(item)
                                
                                promissory_notes_result.append(
                                    {
                                        "invoice_promissory_note_id": str(
                                            item.invoice_promissory_note_id
                                        ),
                                        "promissory_note_id": str(
                                            item.promissory_note_id
                                        ),
                                        "contract_id": str(item.contract_id),
                                    }
                                )
                                break
                            elif amount_related > item.related_amount:
                                    InvoicePromissoryNoteRepository(session).promissory_note_delete(item)                                
                                    promissory_notes_result.append(
                                        {
                                            "invoice_promissory_note_id": str(
                                                item.invoice_promissory_note_id
                                            ),
                                            "promissory_note_id": str(
                                                item.promissory_note_id
                                            ),
                                            "contract_id": str(item.contract_id),
                                        }
                                    )
                                    amount_related = round((amount_related - item.related_amount), 2)
                                    if amount_related <= 0:
                                        break                                        
                            else:
                                item.related_amount = round(
                                    (
                                        item.related_amount
                                        - payment_invoice_result.amount_related
                                    ),
                                    2,
                                )
                                item.related_tax_amount = round(
                                    (
                                        item.related_amount
                                        * Decimal(payment_invoice_result.tax_number)
                                    ),
                                    2,
                                )
                                item.updated_by = context["email"]
                                item.updated_at = pendulum.now(tz=TZ)

                                InvoicePromissoryNoteRepository(
                                    session
                                ).promissory_note_add(item)

                                item_update = replace_to_str(item.model_dump())

                                promissory_notes_result.append(item_update)

                        for item_promissory_id in  promissory_note_ids:
                            promissory_note_balance = InvoicePromissoryNoteRepository(session).get_balance_promissory_note(
                                item_promissory_id,
                            )

                            promissory_note_temporal = InvoicePromissoryNoteRepository(session).get_promissory_note_id(
                                item_promissory_id
                            )

                            object_status_id = PromissoryNote.PENDIENTE.value
                            if promissory_note_balance:
                                object_status_id = (
                                    PromissoryNote.TOTALMENTE.value
                                    if promissory_note_balance.balance == 0
                                    else (
                                        PromissoryNote.PARCIALMENTE.value
                                        if promissory_note_balance.balance != promissory_note_temporal.amount
                                        else PromissoryNote.PENDIENTE.value
                                    )
                                )
                            promissory_note_temporal.object_status_id = object_status_id
                            InvoicePromissoryNoteRepository(
                                session
                                ).promissory_note_add(promissory_note_temporal)

                new_invoice_balance = RelationshipPaymentInvoiceRepository(
                    session
                ).calc_invoice_balance_on_payment_disapply(payment_invoice_id)
                logger.debug(
                    f"desaplicacion de pago: invoice_balance: {new_invoice_balance}"
                )
                InvoiceRepository(Invoices, session_manager).update_balance_column(
                    payment_invoice_result.invoice_id, new_invoice_balance
                )

                RelationshipPaymentInvoiceRepository(session).payment_invoice_delete(
                    payment_invoice_id
                )

                invoice_balance, total_invoice = calc_invoice_balance(
                    session, payment_invoice_result.invoice_id
                )

                try:
                    contract_balance = ContractRepository(session)
                    for contract_id in contracts:
                        contract_balance.update_paid_billing_amount_contract(
                            {
                                "contract_id": contract_id,
                                "column": "paid_amount",
                                "new_amount": contract_balance.paid_amount_contract(
                                    contract_id
                                ),
                                "user": context["email"],
                            }
                        )
                except Exception as e:
                    logger.error(f"update_balance_paid_amount: {e}")
                    session.rollback()
                    return Err(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")

                if invoice_balance == 0:
                    object_status_id = Facturas.PAGADA.value
                else:
                    invoice_balance = round(Decimal(invoice_balance), 2)
                    if (
                        invoice_balance != total_invoice
                        and subsidiary_id == Subsidiaries.NACIONAL.value
                    ):
                        object_status_id = Facturas.PAGADA_PARCIALMENTE.value
                    else:
                        object_status_id = Facturas.PENDIENTE_DE_PAGO.value

                update_object_status(
                    session,
                    Invoices,
                    payment_invoice_result.invoice_id,
                    object_status_id,
                )

                invoices_ids.append(payment_invoice_result.invoice_id)
                relationship_result.append(
                    {
                        "payment_invoice_id": payment_invoice_id,
                        "payment_invoice_relation_date": payment_invoice_result.payment_invoice_relation_date,
                    }
                )

            update_object_status(
                session, Payment, payment_id, Pagos.SIN_APLICAR_COPAN.value
            )

            payment_invoice_repo = RelationshipPaymentInvoiceRepository(session)
            total_payment, amount_related_payment = (
                payment_invoice_repo.verify_available_payment(payment_id)
            )
            balance = round(Decimal(total_payment) - Decimal(amount_related_payment), 2)
            logger.debug(f"desaplicacion de pago: balance: {balance}")
            PaymentRepository(session).update_balance_column(payment_id, balance)

            try:

                payments_result = [
                    {
                        "payment_id": item.payment_id,
                        "object_status_id": item.object_status_id,
                    }
                    for item in RelationshipPaymentInvoiceRepository(
                        session
                    ).get_document_by_id(Payment, [payment_id])
                ]

                invoices_result = [
                    {
                        "invoice_id": item.invoice_id,
                        "object_status_id": item.object_status_id,
                    }
                    for item in RelationshipPaymentInvoiceRepository(
                        session
                    ).get_document_by_id(Invoices, invoices_ids)
                ]

                data_domain = {
                    "payments": [replace_to_str(item) for item in payments_result],
                    "invoices": [replace_to_str(item) for item in invoices_result],
                    "relationship": [
                        replace_to_str(item) for item in relationship_result
                    ],
                    "promissory_notes": promissory_notes_result,
                }

                DOMAIN_EVENTS[context["event"]][0]["data"] = data_domain
                
                return Ok({"status": OkMessage.SUCCESSFUL_OPERATION.name})
            except Exception as e:
                logger.error(f"create_relationship_payment_invoice: {e}")
                return Err(ErrorMessage.PAYMENT_NO_FOUND.value)
    except Exception as e:
        logger.error(f"Action: delete_relationship_payment_invoice: {e}")
        return Err(ErrorMessage.PAYMENT_COULD_NOT_BE_RELEASED.value)


@register_action("billing-collect.payment-invoice-detail.list.in")
def get_payment_invoice_list(data, context):
    payment_id = data["payment_id"]
    result = {}
    try:
        session = SessionManager().session
        with session.begin():
            payment_invoice = RelationshipPaymentInvoiceRepository(
                session
            ).get_relationship_payment_invoice_detail(payment_id)

            return Ok(payment_invoice)

    except Exception as e:
        logger.error(f"get_payment_invoice_list: {e}")
        return Err(ErrorMessage.PAYMENT_NO_FOUND.value)


def calc_retention(data, session):
    payment_invoice_row = data
    try:

        invoice_data = RelationshipPaymentInvoiceRepository(
            session
        ).get_invoice_retention(payment_invoice_row.get("invoice_id"))

        if invoice_data:
            if invoice_data.retention > 0:
                retention_invoice = round(
                    Decimal(invoice_data.retention) / Decimal(invoice_data.subtotal), 2
                )

                if retention_invoice >= DecimalsLimits.NUMBER_FOR_RETENTION.value:
                    percentage_retention = Decimal(0.06)
                elif retention_invoice < DecimalsLimits.NUMBER_FOR_RETENTION.value:
                    percentage_retention = Decimal(0.03)

                tax_retention = CatTaxesRepository(session).get_by_number(
                    percentage_retention
                )

                # OBTENEMOS LA TASA DE IVA Y RESTAMOS LA RETENCIóN PARA QUE ESE CALCULADO SE DIVIDA ENTRE EL MONTO DEL PAGO
                tax_amount_calculate = (
                    Decimal(invoice_data.tax_number) - percentage_retention
                ) + 1

                # Se obtiene el subtotal del pago
                subtotal_payment = round(
                    Decimal(payment_invoice_row.get("amount_total"))
                    / tax_amount_calculate,
                    2,
                )

                # Calculando el monto de retención
                amonto_retention = subtotal_payment * percentage_retention

                # Calcular el monto IVA
                amount_tax = round((subtotal_payment * invoice_data.tax_number), 2)

                total_amount = round(
                    (subtotal_payment + amount_tax) - amonto_retention, 2
                )

                payment_invoice_row["amount_total"] = total_amount
                payment_invoice_row["amount_tax"] = amount_tax
                payment_invoice_row["amount_related"] = round(subtotal_payment, 2)
                payment_invoice_row["amount_retention"] = amonto_retention
                payment_invoice_row["tax_id"] = str(tax_retention)

            else:

                subtotal_new = Decimal(payment_invoice_row.get("amount_total")) / (
                    1 + Decimal(invoice_data.tax_number)
                )
                amount_tax = (
                    Decimal(payment_invoice_row.get("amount_total")) - subtotal_new
                )

                payment_invoice_row["amount_related"] = round(subtotal_new, 2)
                payment_invoice_row["amount_tax"] = round(amount_tax, 2)
                payment_invoice_row["amount_retention"] = 0

        return payment_invoice_row

    except Exception as e:
        logger.error(f"calc_retention: {e}")
        return payment_invoice_row


def calc_financial_expense(
    data, financial_expense_received, doc_len, doc_type, session
):
    try:

        financial_expense_applied = financial_expense_exist(
            data.get("payment_id"), session
        )

        financial_expense_balance = (
            financial_expense_received - financial_expense_applied
        )

        new_subtotal = Decimal(data.get("amount_total"))

        if not financial_expense_applied == financial_expense_received:
            new_subtotal = Decimal(
                Decimal(data.get("amount_total")) - financial_expense_balance
            )

        if doc_type == CatDocumentTypes.PAGO.name:
            if new_subtotal < 0:
                logger.error(
                    f"calc_financial_expense: financial_expense_exceeds_subtotal: sub {data.get('amount_total')}, GF={financial_expense_balance}"
                )
                return Err(ErrorCode.FINANCIAL_EXPENSE_EXCEEDS.value)
            data["amount_related"] = new_subtotal
            data["amount_total"] = new_subtotal
            data["financial_expense"] = financial_expense_balance
            return data, financial_expense_balance
        if new_subtotal < 0 and doc_len == 1:
            logger.error(
                f"calc_financial_expense: financial_expense_exceeds_subtotal: sub {data.get('amount_total')}, GF={financial_expense_balance}"
            )
            return Err(ErrorCode.FINANCIAL_EXPENSE_EXCEEDS.value)

        new_financial_expense = financial_expense_balance

        if doc_len > 1:
            if financial_expense_balance >= data.get("amount_total"):
                new_financial_expense = data.get("amount_total")
                new_subtotal = 0

        data["amount_related"] = new_subtotal
        data["amount_total"] = new_subtotal
        data["financial_expense"] = new_financial_expense
        return data, financial_expense_balance

    except Exception as e:
        logger.error(f"calc_financial_expense: {e}")
        return Err(ErrorCode.FINANCIAL_EXPENSE_EXCEEDS.value)


def financial_expense_exist(payment_id, session):
    try:

        financial_expense = RelationshipPaymentInvoiceRepository(session).Validate_GF(
            payment_id
        )

        financial_expense = financial_expense if financial_expense else 0

        return financial_expense

    except Exception as e:
        logger.error(f"financial_expense_exist: {e}")
        return Err(ErrorCode.FINANCIAL_EXPENSE_EXCEEDS.value)


def validate_floats(data):
    for key, value in vars(data).items():
        if (
            key
            in (
                "total_amount",
                "subtotal_amount",
                "tax_amount",
                "financial_expense",
                "retention",
            )
            and value is None
        ):
            setattr(data, key, 0)

    return data


@register_action("billing-collect.get-corporate-payments.list.in")
def get_payment_invoice_list(data, context):
    try:
        filter = FilterBilling(**data)
        return execute_action(
            "get_payment_invoice_list", "get_list_corporate_payments", filter, context
        )
    except Exception as e:
        logger.error(
            f"\nError at get_payment_invoice_list action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}


@register_action("billing-collect.get-all-payments.list.in")
def get_all_payments_list(data, context):
    try:
        return execute_action(
            "get_all_payments_list", "get_all_payments", data, context
        )
    except Exception as e:
        logger.error(
            f"\nError at get_all_payments_list action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}


@register_action("billing-collect.get-subsidiaries-names.list.in")
def get_subsidiaries_names_list(data, context):
    try:
        return execute_action(
            "get_subsidiaries_names_list", "get_list_subsidiaries_names", data, context
        )
    except Exception as e:
        logger.error(
            f"\nError at get_subsidiaries_list action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}


@register_action("billing-collect.bank-deposit.update.in")
def payment_transfer(data, context):
    try:
        payments_to_update = data.get("modified_payment", [])
        if not payments_to_update:
            return {"error": "payments_to_update not provided"}
        isLocal = 0
        for payment in payments_to_update:
            if "total_amount" in payment and payment["total_amount"]:
                try:
                    payment["total_amount"] = payment["total_amount"]
                except Exception:
                    return {
                        "error": f"Invalid total_amount value: {payment['total_amount']}"
                    }
            if "operation_number" in payment:
                payment["operation_number"] = (
                    payment["operation_number"]
                    if is_valid_int(payment["operation_number"])
                    else "0"
                )
            if "exchange_type" in payment and payment["exchange_type"]:
                payment["exchange_type"] = (
                    payment["exchange_type"]
                    if is_valid_int(payment["exchange_type"])
                    else "0"
                )
            isLocal = 1 if payment.get("sucursal_destino", None) != Subsidiaries.NACIONAL.value else 0

        payments = execute_action(
            "payment_transfer", "payment_transfer", payments_to_update, context
        )

        dataPayment = payments.value

        result = ""
        if isinstance(payments, Ok) and not (
            isinstance(dataPayment, dict) and bool(dataPayment.get("error", ""))
        ):
            result = build_payment_data(context, dataPayment)
            if isinstance(result, Ok):
                if isLocal:
                    DOMAIN_EVENTS[context["event"]][0]["data"] = None
                    DOMAIN_EVENTS[context["event"]][1]["data"] = result.value
                else:
                    DOMAIN_EVENTS[context["event"]][0]["data"] = deep_type_to_string(
                        result.value
                    )
                    DOMAIN_EVENTS[context["event"]][1]["data"] = None

                logger.info(
                    f"New transfer data OUT: {json.dumps(dataPayment, indent=4, default=str)}"
                )
        else:
            logger.error(
                f"\nError at create Bank_repository: {payments.value.get('error', '')}\n"
            )
            return Err(
                f"Problema con datos del pago: {payments.value.get('error', '')}"
            )

        return Ok("Pagos creados correctamente")
    except Exception as e:
        logger.error(f"\nError at update_payments action: {str(e)}, data: {data}\n")
        return {"error": str(e)}


@register_action("billing-collect.payment-applied.list.in")
def get_payment_applied_list(filters, context):
    result = {}
    filters_payment = FilterBilling(**filters)
    try:
        session = SessionManager().session
        with session.begin():
            payment_invoice = PaymentRepository(session).get_payment_application_list(
                filters_payment
            )

            return Ok(payment_invoice)

        if not payment_invoice:
            return Ok([])
        return Ok(payment_invoice)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

@register_action("billing-collect.edit-payment.update.in")
def edit_payment(data, context):
    try:
        payments = data.get("edit_payment_body", [])
        if not payments:
            return {"error": "payments not provided"}
        for payment in payments:
            if "total_amount" in payment and payment["total_amount"]:
                try:
                    payment["total_amount"] = Decimal(payment["total_amount"])
                except Exception:
                    return {
                        "error": f"Invalid total_amount value: {payment['total_amount']}"
                    }
            if "operation_number" in payment:
                payment["operation_number"] = (
                    int(payment["operation_number"])
                    if is_valid_int(payment["operation_number"])
                    else 0
                )
            if "exchange_type" in payment and payment["exchange_type"]:
                payment["exchange_type"] = (
                    Decimal(payment["exchange_type"])
                    if is_valid_int(payment["exchange_type"])
                    else 0
                )
        results = execute_action("edit_payment", "edit_payment", payments, context)

        result, new_payment = results.value

        if new_payment:
            response = build_payment_data(context, new_payment)
            if isinstance(response, Err):
                return response
        else:
            DOMAIN_EVENTS[context["event"]][0]["data"] = None

        if isinstance(results, Ok):
            logger.info(
                f" Edit Bank Deposit data OUT: {json.dumps(result, indent=4, default=str)}"
            )
            DOMAIN_EVENTS[context["event"]][1]["data"] = deep_type_to_string(result)

        return Ok("Bank deposit editado correctamente - " + datetime.now().isoformat())
    except Exception as e:
        logger.error(f"\nError at edit_payment action: {str(e)}, data: {data}\n")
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
            f"\nError at get_associated_payments action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}


@register_action("billing-collect.debug-payment.update.in")
def debug_bank_deposit(data, context):
    try:
        payment_id = data.get("debug_payment_id")
        if not payment_id:
            return {"error": "payment_id not provided"}
        result = execute_action("debug_payment", "debug_payment", payment_id, context)

        if isinstance(result, Ok):
            logger.info(
                f" Debug Bank Deposit data OUT: {json.dumps(result.value, indent=4, default=str)}"
            )
            DOMAIN_EVENTS[context["event"]][0]["data"] = deep_type_to_string(
                result.value
            )

        return Ok("Debug correcto")
    except Exception as e:
        logger.error(f"\nError at debug_payment action: {str(e)}, data: {data}\n")
        return {"error": str(e)}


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


@register_action("billing-collect.identified-payments.create.in")
def create_identified_payments(data, context):
    try:
        logger.info("Inicio del proceso para crear pagos identificados.")

        with SessionManager() as session_manager:
            session = session_manager.session
            with session.begin():
                identified_payments = IdentifiedPaymentsRepository(session)
                payments_repo = PaymentRepository(session)
                customers_repo = CustomerRepository(session_manager)
                banc_deposits_repo = BankDepositRepository(session_manager)
                formapago_repo = CatFormaPagoRepository(session_manager)
                concept_repo = ConceptPaymentRepository(session_manager)
                tax_repo = CatalogCatTaxesRepository(CatTaxes, session_manager)

                identified_payments_list = data.get("identified_payments") or data.get(
                    "idenfied_payments", []
                )
                logger.debug(
                    f"Lista de pagos identificados recibida: {identified_payments_list}"
                )

                if not isinstance(identified_payments_list, list):
                    return Err(ErrorMessage.FORMAT_IDENTIFIED_PAYMENT.value)

                created_by = context.get("email")

                for payment in identified_payments_list:
                    customer_short_name = payment.get("customer_short_name", "").strip()
                    customer_id = customers_repo.exist_customer_by_short_name(
                        customer_short_name
                    )

                    if not customer_id:
                        return Err(
                            f"Cliente con short_name '{customer_short_name}' no se encuentra en la base de datos."
                        )

                    if not payment.get("cat_formapago_sat"):
                        return Err("El campo 'cat_formapago_sat' es obligatorio.")
                    if not payment.get("cat_concept_payment"):
                        return Err("El campo 'cat_concept_payment' es obligatorio.")

                    cat_formapago_id = formapago_repo.get_id_by_short_name(
                        payment.get("cat_formapago_sat")
                    )
                    if not cat_formapago_id:
                        return Err(
                            f"Forma de pago '{payment.get('cat_formapago_sat')}' no encontrada."
                        )

                    cat_concept_payment_id = concept_repo.get_id_by_short_name(
                        payment.get("cat_concept_payment")
                    )
                    if not cat_concept_payment_id:
                        return Err(
                            f"Concepto de pago '{payment.get('cat_concept_payment')}' no encontrado."
                        )

                    tax_percentage = float(payment.get("tax_percentage", "0").strip())
                    payment_amount = float(
                        str(payment.get("payment_amount", "0")).replace(",", "").strip()
                    )
                    tax_amount = round(payment_amount * (tax_percentage / 100), 2)
                    subtotal_amount = round(payment_amount - tax_amount, 2)
                    cat_tax_id = tax_repo.get_cat_tax_id_by_tax_percentage(
                        tax_percentage
                    )

                    payment.update(
                        {
                            "cat_formapago_sat_id": cat_formapago_id,
                            "cat_concept_payment_id": cat_concept_payment_id,
                            "updated_by": created_by,
                            "created_by": created_by,
                            "customer_id": str(customer_id),
                            "tax_amount": tax_amount,
                            "subtotal_amount": subtotal_amount,
                            "cat_tax_id": str(cat_tax_id) if cat_tax_id else None,
                        }
                    )

                matched_payments = (
                    identified_payments.exist_identified_payment_in_payment_sap(
                        identified_payments_list
                    )
                )
                matched_dict = {
                    (p.get("reference") or "").strip().upper(): p.get("payment_id")
                    for p in matched_payments
                }
                matched_refs = set(matched_dict.keys())

                already_related_ids = identified_payments.get_related_payment_ids()
                used_payment_ids = set()

                for payment in identified_payments_list:
                    reference = (payment.get("reference") or "").strip().upper()
                    payment_id = matched_dict.get(reference)
                    if payment_id and payment_id not in used_payment_ids:
                        payment["payment_id"] = payment_id
                        used_payment_ids.add(payment_id)

                not_related = [
                    p
                    for p in identified_payments_list
                    if not p.get("payment_id")
                    or p.get("payment_id") not in already_related_ids
                ]

                logger.debug(f"Pagos a insertar: {not_related}")

                unmatched = [
                    p
                    for p in identified_payments_list
                    if (p.get("reference") or "").strip().lower() not in matched_refs
                ]

                if not_related:
                    logger.info(
                        f"Se insertarán {len(not_related)} pagos identificados nuevos o desasociados."
                    )
                    identified_payments.add_identified_payment(
                        {"identified_payments": not_related}
                    )

                    for p in not_related:
                        payment_id = p.get("payment_id")
                        if payment_id:
                            identified_payments.update_customer_id_for_payment(
                                payment_id=payment_id,
                                customer_id=p["customer_id"],
                                tax_amount=p.get("tax_amount"),
                                subtotal_amount=p.get("subtotal_amount"),
                                cat_tax_id=p.get("cat_tax_id"),
                                cat_formapago_sat_id=p.get("cat_formapago_sat_id"),
                                cat_concept_payment_id=p.get("cat_concept_payment_id"),
                                updated_by=created_by,
                                balance=p.get("payment_amount", 0),
                            )
                        else:
                            logger.warning(
                                f"Pago sin payment_id, se omite la actualización: reference='{p.get('reference')}'"
                            )

                    for payment_data in not_related:
                        payment_id = payment_data.get("payment_id")
                        if not payment_id:
                            logger.warning(
                                f"No se puede procesar partial_payment_create_in sin payment_id: reference='{payment_data.get('reference')}'"
                            )
                            continue

                        payment = payments_repo.get_payment_id(
                            payment_data["payment_id"]
                        )
                        customer_id = (
                            payment_data.get("customer_id") or payment.customer_id
                        )
                        bank_deposit_obj = banc_deposits_repo.get_payment_id(
                            payment.bank_deposit_id
                        )

                        payment_dict = {
                            "payment_id": str(payment.payment_id),
                            "total_amount": str(payment.total_amount),
                            "subtotal_amount": str(payment.subtotal_amount),
                            "tax_amount": str(payment.tax_amount),
                            "financial_expense": str(payment.financial_expense),
                            "cat_moneda_sat_id": str(payment.cat_moneda_sat_id),
                            "bank_account": str(payment.bank_account),
                            "bank_link": str(payment.bank_link),
                            "cat_banking_institution_id": str(
                                payment.cat_banking_institution_id
                            ),
                            "reference_bankfeed": str(payment.reference_bankfeed),
                            "serial_number": str(payment.serial_number),
                            "payment_date": str(payment.payment_date),
                            "description": str(payment.description),
                            "bank_deposit_id": str(payment.bank_deposit_id),
                            "cat_tax_id": str(payment.cat_tax_id),
                            "customer_id": str(customer_id),
                            "cat_formapago_sat_id": str(payment.cat_formapago_sat_id),
                            "cat_concept_payment_id": str(
                                payment.cat_concept_payment_id
                            ),
                        }

                        partial_payment_data = {
                            "payment": [payment_dict],
                            "bank_deposit": (
                                filter_bank_deposit_fields(
                                    bank_deposit_obj.model_dump(mode="json")
                                )
                                if bank_deposit_obj
                                else None
                            ),
                        }

                        logger.info(
                            f"Ejecutando partial_payment_create_in con: {partial_payment_data}"
                        )
                        DOMAIN_EVENTS[context["event"]][0][
                            "data"
                        ] = partial_payment_data

                response = {
                    "status": OkMessage.SUCCESSFUL_OPERATION.name,
                    "inserted_count": len(not_related),
                    "inserted_references": [p.get("reference") for p in not_related],
                    "inserted_payment_ids": [
                        p.get("payment_id") for p in not_related if p.get("payment_id")
                    ],
                    "unmatched_count": len(unmatched),
                    "unmatched_references": [p.get("reference") for p in unmatched],
                    "unmatched_payment_ids": [
                        p.get("payment_id") for p in unmatched if p.get("payment_id")
                    ],
                }

                logger.info(f"Proceso completado. Resumen: {response}")
                return Ok(response)

    except Exception as e:
        logger.critical(f"Error crítico en create_identified_payments: {e}")
        return Err(f"{e}")


@register_action("billing-collect.identified-payments.list.in")
def generate_payment_invoice_proposal(data, context):
    try:
        logger.info("Inicio de ejecución de generate_payment_invoice_proposal")

        session = SessionManager().session
        with session.begin():
            filters = FilterBilling(**data)
            logger.debug(f"Filtros construidos: {filters}")

            identified_payments = IdentifiedPaymentsRepository(session)
            results = identified_payments.get_proposal_by_customer_invoice_payment(
                filters
            )

            if not results:
                logger.warning("No se encontraron propuestas de pago.")
                return Ok(
                    {
                        "total_results": 0,
                        "page": filters.page,
                        "max_rows": filters.max_rows,
                        "data": [],
                    }
                )

            proposal_data = []
            for row in results:
                proposal_data.append(
                    {
                        "payment_id": str(row.payment_id),
                        "payment_date": row.payment_date.strftime("%Y-%m-%d"),
                        "reference_bankfeed": row.reference_bankfeed,
                        "financial_expense": float(row.financial_expense or 0),
                        "customer_id": str(row.customer_id),
                        "customer_short_name": row.customer_short_name,
                        "customer_name": row.customer_name,
                        "company_id": str(row.company_id),
                        "payment_amount": round(float(row.payment_amount or 0), 2),
                        "payment_balance": float(row.payment_balance or 0),
                        "payment_tax_id": str(row.payment_tax_id),
                        "cat_formapago_sat_id": str(row.cat_formapago_sat_id),
                        "forma_pago": row.forma_pago,
                        "cat_concept_payment_id": str(row.cat_concept_payment_id),
                        "concept_payment": row.concept_payment,
                        "moneda": row.moneda,
                        "moneda_short_name": row.moneda_short_name,
                        "banking_institution": row.banking_institution,
                        "invoice_id": str(row.invoice_id),
                        "folio": row.folio,
                        "date_invoice": row.date_invoice.strftime("%Y-%m-%d"),
                        "invoice_amount": round(float(row.invoice_amount or 0), 2),
                        "invoice_subtotal": float(row.invoice_subtotal or 0),
                        "invoice_tax_id": str(row.invoice_tax_id),
                        "invoice_balance": round(float(row.invoice_balance or 0), 2),
                        "payment_status_name": row.payment_status_name,
                        "invoice_status_name": row.invoice_status_name,
                    }
                )

            start_index = filters.page * filters.max_rows
            end_index = start_index + filters.max_rows
            paginated_data = proposal_data[start_index:end_index]

            logger.info(
                f"Se retornan {len(paginated_data)} resultados paginados de un total de {len(proposal_data)}."
            )
            return Ok(
                {
                    "total_results": len(proposal_data),
                    "page": filters.page,
                    "max_rows": filters.max_rows,
                    "data": paginated_data,
                }
            )

    except Exception as e:
        logger.critical(f"Error crítico en generate_payment_invoice_proposal: {e}")
        return Err(f"{e}")


@register_action("billing-collect.notification-identified-payments.create.in")
def generate_notification_portal_payment(data, context):
    try:
        logger.info("Inicio de ejecución de generate_notification_portal_payment")

        session = SessionManager().session
        with session.begin():
            payment_repo = IdentifiedPaymentsRepository(session)

            payments_ids = data.get("payments_ids", [])
            invoices_folios = data.get("invoices_formatted_folio", [])

            logger.debug(f"IDs de pagos recibidos: {payments_ids}")
            logger.debug(f"Folios de facturas recibidos: {invoices_folios}")

            if not payments_ids or not invoices_folios:
                logger.warning(
                    "Faltan datos requeridos: payments_ids o invoices_formatted_folio"
                )
                return Err("Faltan datos: payments_ids o invoices_formatted_folio")

            payment_invoice_data = payment_repo.get_complete_payment_invoice_mapping(
                payments_ids, invoices_folios
            )
            logger.info("Se obtuvo correctamente el mapeo de pagos y facturas.")
            logger.debug(f"Payment-Invoice Data Mapping: {payment_invoice_data}")

            notifications = get_notification_portal_payments_invoices(session)
            logger.info("Se obtuvieron las notificaciones configuradas.")
            logger.debug(f"Notifications: {notifications}")

            if not notifications:
                logger.warning("No se encontraron notificaciones configuradas.")
                return Err("No hay notificaciones configuradas.")

            notificacion_enviada = False

            for item_notification in notifications:
                if (
                    item_notification.get("name")
                    == "application_portal_payments_invoices"
                ):
                    logger.info(
                        "Se encontró la notificación esperada: application_portal_payments_invoices"
                    )
                    generate_payment_invoice_notification(
                        payment_invoice_data,
                        item_notification,
                        session,
                        context["event"],
                    )
                    notificacion_enviada = True

            if not notificacion_enviada:
                logger.warning(
                    "No se encontró una notificación con name = 'application_portal_payments_invoices'"
                )
                return Err(
                    "No se encontró una notificación con name = 'application_portal_payments_invoices'."
                )

            logger.info("Notificación generada correctamente.")
            return Ok("Notificación generada correctamente.")

    except Exception as e:
        logger.critical(f"Error crítico en generate_notification_portal_payment: {e}")
        return Err(f"{e}")


def generate_payment_invoice_notification(
    payment_invoice_data, structure, session, event
):
    try:
        logger.info("Iniciando generación de notificación para portal de pagos")

        new_structure = structure.copy()

        logger.debug("Generando HTML para la tabla de pagos-facturas...")
        html_table = generate_payment_invoice_table_html(payment_invoice_data)
        logger.debug("HTML generado correctamente.")

        del new_structure["name"]
        new_structure["notification_id"] = str(uuid7())
        logger.debug(
            f"UUID de notificación generado: {new_structure['notification_id']}"
        )

        data_map = {
            "customer_name": payment_invoice_data["data"].get("customer_name", "---"),
            "short_name": payment_invoice_data["data"].get(
                "customer_short_name", "---"
            ),
            "total_amount": f"{sum(p.get('total_amount', 0) for p in payment_invoice_data['data'].get('payments', [])):,.2f}",
            "payment_invoice": html_table,
        }

        logger.debug("Comenzando reemplazo de claves en la estructura de contenido.")
        for i, item in enumerate(new_structure.get("content", [])):
            try:
                key = item.get("key")
                item["value"] = data_map.get(key, "---")
                item.pop("key", None)
            except Exception as e:
                logger.error(f"[{i}] Error procesando item de content: {e}")
                logger.error(traceback.format_exc())

        new_structure = {"notification_data": replace_to_str(new_structure)}
        logger.debug("Estructura final de notificación preparada correctamente.")

        result = send_notification(new_structure, event)
        logger.info(f"Resultado del envío de notificación: {result}")

    except Exception as e:
        logger.critical(f"Error crítico en generate_payment_invoice_notification: {e}")
        logger.error(traceback.format_exc())


def build_html_row(payment, invoice, promissory_by_folio, customer_short_name):
    reference = payment.get("reference_bankfeed", "---")
    company_name = payment.get("company_name", "---")
    moneda_payment = payment.get("moneda_payment", "---")
    monto = payment.get("total_amount", 0)
    fecha_pago = payment.get("payment_date", "---")
    tipo_cambio = payment.get("exchange_rate", 1)

    folio = invoice.get("folio", "---")
    contrato = invoice.get("contract_short_name", "---")
    moneda_factura = invoice.get("moneda_invoice", "---")
    monto_factura = invoice.get("total_amount", 0)
    fecha_factura = invoice.get("invoice_date", "---")
    payment_aplication_date = invoice.get("payment_aplication_date", "---")

    monto_relacionado = invoice.get("amount_total", 0)
    fecha_aplicacion = invoice.get("relation_date", "---")

    pagarés = promissory_by_folio.get(folio, [])

    if not pagarés:
        logger.debug(f"Generando fila para factura sin pagarés: {folio}")
        return f"""
        <tr>
            <td>{customer_short_name}</td>
            <td>{company_name}</td>
            <td>{reference}</td>
            <td>{moneda_payment}</td>
            <td>{monto:,.2f}</td>
            <td>{fecha_pago}</td>
            <td>{folio}</td>
            <td>{contrato}</td>
            <td>{moneda_factura}</td>
            <td>{tipo_cambio}</td>
            <td>{monto_factura:,.2f}</td>
            <td>{fecha_factura}</td>
            <td>{monto_relacionado:,.2f}</td>
            <td>{payment_aplication_date}</td>
            <td>{fecha_aplicacion}</td>
            <td>---</td>
            <td>---</td>
            <td>---</td>
        </tr>
        """
    else:
        html_rows = ""
        logger.debug(f"Generando filas para factura con pagarés: {folio}")
        for pagare in pagarés:
            tipo_pagare = pagare.get("promissory_note_type", "---")
            monto_pagare = pagare.get("related_amount", 0)
            documento = "DOC-001"
            html_rows += f"""
            <tr>
                <td>{customer_short_name}</td>
                <td>{company_name}</td>
                <td>{reference}</td>
                <td>{moneda_payment}</td>
                <td>{monto:,.2f}</td>
                <td>{fecha_pago}</td>
                <td>{folio}</td>
                <td>{contrato}</td>
                <td>{moneda_factura}</td>
                <td>{tipo_cambio}</td>
                <td>{monto_factura:,.2f}</td>
                <td>{fecha_factura}</td>
                <td>{monto_relacionado:,.2f}</td>
                <td>{payment_aplication_date}</td>
                <td>{fecha_aplicacion}</td>
                <td>{tipo_pagare}</td>
                <td>{documento}</td>
                <td>{monto_pagare:,.2f}</td>
            </tr>
            """
        return html_rows


def generate_payment_invoice_table_html(payment_invoice_data):
    logger.info("Generando tabla HTML para notificación de pagos identificados.")

    data = payment_invoice_data.get("data", {})
    customer_short_name = data.get("customer_short_name", "---")
    customer_name = data.get("customer_name", "---")

    html = """
    <table border="1" style="border-collapse: collapse; width: 100%; font-size: 12px;">
        <thead>
            <tr>
                <th>Cliente</th>
                <th>Razón Social</th>
                <th>Referencia SAP</th>
                <th>Moneda</th>
                <th>Monto</th>
                <th>Fecha de pago</th>
                <th>Folio Factura</th>
                <th>Contrato</th>
                <th>Moneda Factura</th>
                <th>Tipo de Cambio</th>
                <th>Monto Factura</th>
                <th>Fecha de factura</th>
                <th>Monto aplicado</th>
                <th>Fecha de aplicación</th>
                <th>Fecha de aplicación contable</th>
                <th>Tipo Pagare</th>
                <th>Documento</th>
                <th>Monto aplicado a pagaré</th>
            </tr>
        </thead>
        <tbody>
    """

    payments = data.get("payments", [])
    invoices = data.get("invoices", [])
    promissory_notes = data.get("promissory_notes", [])

    logger.debug(f"Cantidad de pagos: {len(payments)}")
    logger.debug(f"Cantidad de facturas: {len(invoices)}")
    logger.debug(f"Cantidad de pagarés: {len(promissory_notes)}")

    promissory_by_folio = {}
    for promissory in promissory_notes:
        folio = promissory.get("formatted_folio")
        if folio not in promissory_by_folio:
            promissory_by_folio[folio] = []
        promissory_by_folio[folio].append(promissory)

    if len(payments) == 1 and len(invoices) > 1:
        logger.debug("Caso: Un solo pago, múltiples facturas")
        payment = payments[0]
        for invoice in invoices:
            html += build_html_row(
                payment, invoice, promissory_by_folio, customer_short_name
            )
    else:
        logger.debug("Caso: múltiples pagos y facturas (emparejamiento por zip)")
        for payment, invoice in zip(payments, invoices):
            html += build_html_row(
                payment, invoice, promissory_by_folio, customer_short_name
            )

    html += """
        </tbody>
    </table>
    """

    logger.info("Tabla HTML generada correctamente.")
    return html


@register_action("billing-collect.propost-payments-invoices.list.in")
def generate_proposal_by_customer_invoice_payment(data, context):
    try:
        logger.info(
            "Iniciando ejecución de generate_proposal_by_customer_invoice_payment"
        )

        session = SessionManager().session
        with session.begin():
            proposal_repo = IdentifiedPaymentsRepository(session)
            filters = FilterBilling(**data)

            logger.debug(f"Filtros recibidos: {filters}")

            proposals = proposal_repo.get_proposal_by_customer_invoice_payment(filters)
            logger.info(f"Total de propuestas obtenidas: {len(proposals)}")

            payment_id_filter = data.get("payment_id")
            has_name = "name" in data

            if payment_id_filter:
                proposals = [
                    p for p in proposals if str(p.payment_id) == payment_id_filter
                ]
                logger.debug(
                    f"Filtrando por payment_id específico: {payment_id_filter}"
                )
                if not proposals:
                    logger.warning(
                        f"No se encontró el pago con payment_id: {payment_id_filter}"
                    )
                    return Err(
                        f"No se encontró el pago con payment_id: {payment_id_filter}"
                    )

            grouped_data = {}

            logger.debug("Agrupando propuestas por cliente y pago.")
            for proposal in proposals:
                if proposal.folio is None:
                    logger.warning(f"Propuesta sin folio ignorada: {proposal}")
                    continue

                customer_id = str(proposal.customer_id)
                company_id = str(proposal.company_id)
                payment_id = str(proposal.payment_id)
                invoice_id = str(proposal.invoice_id)

                if customer_id not in grouped_data:
                    grouped_data[customer_id] = {
                        "customer_id": customer_id,
                        "customer_short_name": proposal.customer_short_name,
                        "customer_name": proposal.customer_name,
                        "payments": {},
                        "invoices": [] if not has_name else None,
                    }

                if payment_id not in grouped_data[customer_id]["payments"]:
                    grouped_data[customer_id]["payments"][payment_id] = {
                        "payment_id": payment_id,
                        "payment_date": proposal.payment_date.strftime("%Y-%m-%d"),
                        "reference_bankfeed": proposal.reference_bankfeed,
                        "financial_expense": float(proposal.financial_expense or 0),
                        "description": proposal.forma_pago,
                        "moneda": proposal.moneda,
                        "moneda_short_name": proposal.moneda_short_name,
                        "cat_formapago_sat_id": str(proposal.cat_formapago_sat_id),
                        "forma_pago": proposal.forma_pago,
                        "cat_concept_payment_id": str(proposal.cat_concept_payment_id),
                        "concept_payment": proposal.concept_payment,
                        "banking_institution": proposal.banking_institution,
                        "company_id": company_id,
                        "company_name": proposal.company_name,
                        "payment_amount": float(proposal.payment_amount or Decimal(0)),
                        "payment_tax_id": str(proposal.payment_tax_id),
                        "payment_balance": float(
                            proposal.payment_balance or Decimal(0)
                        ),
                        "payment_status_name": proposal.payment_status_name,
                        "invoices": [] if has_name else None,
                    }

                invoice_entry = {
                    "invoice_id": invoice_id,
                    "folio": proposal.folio,
                    "date_invoice": proposal.date_invoice.strftime("%Y-%m-%d"),
                    "invoice_amount": round(
                        float(proposal.invoice_amount or Decimal(0)), 2
                    ),
                    "invoice_subtotal": float(proposal.invoice_subtotal or Decimal(0)),
                    "invoice_tax_id": str(proposal.invoice_tax_id),
                    "iva_amount": float(proposal.iva_amount or Decimal(0)),
                    "invoice_balance": round(
                        float(proposal.invoice_balance or Decimal(0)), 2
                    ),
                    "contract_id": (
                        str(proposal.contract_id) if proposal.contract_id else ""
                    ),
                    "contract_short_name": proposal.contract_short_name or "",
                    "moneda_invoice": proposal.moneda_invoice,
                    "moneda_invoice_short_name": proposal.moneda_invoice_short_name,
                    "invoice_status_name": proposal.invoice_status_name,
                }

                invoice_entry["total_amount"] = invoice_entry.get("invoice_amount", 0.0)
                invoice_entry["invoice_date"] = invoice_entry.get("date_invoice", "")

                if has_name:
                    if (
                        invoice_entry
                        not in grouped_data[customer_id]["payments"][payment_id][
                            "invoices"
                        ]
                    ):
                        grouped_data[customer_id]["payments"][payment_id][
                            "invoices"
                        ].append(invoice_entry)
                else:
                    if invoice_entry not in grouped_data[customer_id]["invoices"]:
                        grouped_data[customer_id]["invoices"].append(invoice_entry)

            max_rows = int(data.get("max_rows", 10))
            logger.debug(
                f"Aplicando paginación. Máximo de clientes a retornar: {max_rows}"
            )
            paginated_customers = list(grouped_data.values())[:max_rows]

            if not has_name:
                final_response = {
                    "total_results": len(proposals),
                    "page": filters.page,
                    "max_rows": max_rows,
                    "customers": [
                        {
                            "customer_id": customer["customer_id"],
                            "customer_short_name": customer["customer_short_name"],
                            "customer_name": customer["customer_name"],
                            "payments": list(customer["payments"].values()),
                            "invoices": customer["invoices"],
                        }
                        for customer in paginated_customers
                    ],
                }
                logger.info(
                    "Respuesta generada para vista sin nombre (estructura general de clientes)."
                )
                logger.debug(f"Respuesta: {json.dumps(final_response, indent=2)}")
                return Ok(final_response)

            customer_data = next(iter(paginated_customers), None)
            if not customer_data:
                logger.warning(
                    "No se encontraron datos para el cliente en la paginación."
                )
                return Err("No se encontraron datos para el cliente.")

            payment_invoice = {
                "customer_id": customer_data["customer_id"],
                "customer_name": customer_data["customer_name"],
                "customer_short_name": customer_data["customer_short_name"],
                "payments": [],
                "promissory_notes": [],
            }

            for payment in customer_data["payments"].values():

                if float(payment["payment_balance"]) <= 0:
                    logger.debug(
                        f"Saldo del pago {payment['payment_id']} es 0. Se omite de la propuesta."
                    )
                    continue

                payment_with_invoices = {
                    "payment_id": payment["payment_id"],
                    "reference_bankfeed": payment["reference_bankfeed"],
                    "moneda_payment": payment["moneda"],
                    "moneda_short_name": payment["moneda_short_name"],
                    "subtotal": float(payment["payment_amount"]),
                    "total_amount": float(payment["payment_amount"]),
                    "payment_date": payment["payment_date"],
                    "exchange_rate": 1.0,
                    "payment_status_name": payment["payment_status_name"],
                    "invoices": [],
                }

                available_amount = float(payment["payment_balance"])
                remaining_invoices = []

                sorted_invoices = payment["invoices"]

                logger.debug(
                    f"Ordenando facturas para el pago {payment['payment_id']} según criterio: {data.get('name')}"
                )
                if data["name"] == "Facturas de monto mayor a menor":
                    sorted_invoices.sort(
                        key=lambda x: round(float(x.get("invoice_amount", 0)), 2),
                        reverse=True,
                    )
                elif data["name"] == "Facturas de monto menor a mayor":
                    sorted_invoices.sort(
                        key=lambda x: round(float(x.get("invoice_amount", 0)), 2)
                    )
                elif data["name"] == "Facturas de más antigua a más reciente":
                    sorted_invoices.sort(
                        key=lambda x: x.get("date_invoice", "9999-12-31")
                    )
                elif data["name"] == "Facturas de más reciente a más antigua":
                    sorted_invoices.sort(
                        key=lambda x: x.get("date_invoice", "0000-01-01"), reverse=True
                    )

                for invoice in sorted_invoices:
                    invoice_amount = float(invoice.get("invoice_amount", 0))
                    invoice_balance = float(invoice.get("invoice_balance", 0))

                    if invoice_balance <= 0:
                        logger.debug(
                            f"Saldo de la factura {invoice.get('invoice_id')} es 0. Se omite de la propuesta."
                        )
                        continue

                    if available_amount <= 0:
                        logger.debug(
                            f"Saldo del pago agotado ({available_amount}). Ya no se proponen más facturas."
                        )
                        break

                    if available_amount >= invoice_amount:
                        payment_with_invoices["invoices"].append(invoice)
                        available_amount -= invoice_amount
                    else:
                        remaining_invoices.append(invoice)

                payment_invoice["payments"].append(payment_with_invoices)

                if remaining_invoices:
                    if "unsolved_invoices" not in payment_invoice:
                        payment_invoice["unsolved_invoices"] = []
                    payment_invoice["unsolved_invoices"].extend(remaining_invoices)

            final_response = {"payment_invoice": payment_invoice}

            logger.info(
                "Respuesta generada correctamente para vista con nombre (estructura de pago/factura)."
            )
            logger.debug(f"Respuesta: {json.dumps(final_response, indent=2)}")

            return Ok(final_response)

    except Exception as e:
        logger.critical(
            f"Error crítico en generate_proposal_by_customer_invoice_payment: {e}"
        )
        return Err(f"{e}")


@register_action("billing-collect.identified-payments.update.in")
def update_cat_formapago_and_concept_payment_in_payments(data, context):
    try:
        logger.info(
            "Inicio de ejecución de update_cat_formapago_and_concept_payment_in_payments"
        )

        with SessionManager() as session_manager:
            session = session_manager.session
            with session.begin():
                identified_payments_repo = IdentifiedPaymentsRepository(session)
                banc_deposits_repo = BankDepositRepository(session_manager)

                identified_payments_list = data.get("identified_payments", [])
                logger.debug(
                    f"Lista de datos recibida para actualizar: {identified_payments_list}"
                )

                if not isinstance(identified_payments_list, list):
                    logger.warning("El formato de identified_payments no es una lista.")
                    return Err(ErrorMessage.FORMAT_IDENTIFIED_PAYMENT.value)

                updated_payments = (
                    identified_payments_repo.update_formapago_concept_payment(
                        identified_payments_list, updated_by=context.get("email")
                    )
                )

                for payment in updated_payments:
                    customer_id = payment.customer_id
                    bank_deposit_obj = banc_deposits_repo.get_payment_id(
                        payment.bank_deposit_id
                    )

                    payment_dict = {
                        "payment_id": str(payment.payment_id),
                        "total_amount": str(payment.total_amount),
                        "subtotal_amount": str(payment.subtotal_amount),
                        "tax_amount": str(payment.tax_amount),
                        "financial_expense": str(payment.financial_expense),
                        "cat_moneda_sat_id": str(payment.cat_moneda_sat_id),
                        "bank_account": str(payment.bank_account),
                        "bank_link": str(payment.bank_link),
                        "cat_banking_institution_id": str(
                            payment.cat_banking_institution_id
                        ),
                        "reference_bankfeed": str(payment.reference_bankfeed),
                        "serial_number": str(payment.serial_number),
                        "payment_date": str(payment.payment_date),
                        "description": str(payment.description),
                        "cat_tax_id": str(payment.cat_tax_id),
                        "customer_id": str(customer_id),
                        "cat_formapago_sat_id": str(payment.cat_formapago_sat_id),
                        "cat_concept_payment_id": str(payment.cat_concept_payment_id),
                    }

                    partial_payment_data = {
                        "payment": [payment_dict],
                        "bank_deposit": (
                            filter_bank_deposit_fields(
                                bank_deposit_obj.model_dump(mode="json")
                            )
                            if bank_deposit_obj
                            else None
                        ),
                    }

                    logger.info(
                        f"Ejecutando partial_payment_create_in con: {partial_payment_data}"
                    )
                    DOMAIN_EVENTS[context["event"]][0]["data"] = partial_payment_data

        logger.info("Actualización completada exitosamente.")
        return Ok(OkMessage.SUCCESSFUL_OPERATION.name)

    except Exception as e:
        logger.critical(
            f"Error crítico en update_cat_formapago_and_concept_payment_in_payments: {e}"
        )
        return Err(str(e))


def filter_bank_deposit_fields(bank_deposit_dict):
    valid_fields = {
        "bank_deposit_id",
        "bankfeed_payment_id",
        "cat_banking_institution_id",
        "customer_id",
        "subsidiary_id",
        "company_id",
        "concept",
        "bank_account",
        "bank_link",
        "bank_deposit_date",
        "serial_number",
        "cat_formapago_sat_id",
        "total_amount",
        "cat_moneda_sat_id",
        "reference_bankfeed",
        "exchange_type",
        "customers_reference_key",
        "object_status_id",
        "created_by",
        "created_at",
        "updated_by",
        "updated_at",
        "payment_id",
        "operation_number",
        "banco_emisor",
        "rfc_emisor",
        "banco_ordenante",
        "rfc_ordenante",
        "banco_receptor",
        "rfc_receptor",
        "customer_integration_id",
    }
    return {
        k: str(v) if v is not None else ""
        for k, v in bank_deposit_dict.items()
        if k in valid_fields
    }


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
                    local_time = utc_time.astimezone(ZoneInfo("America/Mexico_City"))
                    payment_date = local_time.strftime("%Y-%m-%dT%H:%M:%S.%f%z")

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

                filtered_data = {k: v for k, v in data.items() if k in BankDeposit.__table__.columns.keys()}
                data_bank_deposit = BankDeposit(**filtered_data)

                data_bank_deposit.bank_deposit_date = data.get("payment_date")
                data_bank_deposit.bank_deposit_date = datetime.strptime(
                    (payment_date), "%Y-%m-%dT%H:%M:%S.%f%z"
                )
                data_bank_deposit.object_status_id = (
                    Pagos.ASOCIADO_COPAN.value
                    if data.get("customer_id") is not None
                    else PagosCopan.CREADO.value
                )

                payment_fields = Payment.__fields__.keys()
                filtered_data = {k: v for k, v in data.items() if k in payment_fields}
                data_payment = Payment(**filtered_data)
                data_payment.object_status_id = Pagos.CREADO_COPAN.value
                data_payment.object_status_id = (
                    Pagos.SIN_APLICAR_COPAN.value
                    if data.get("customer_id") is not None
                    else PagosCopan.CREADO.value
                )

                bank_deposit_repository = BankDepositRepository(session_manager)

                exist_bank_deposit = bank_deposit_repository.validate_bank_deposit_exist(
                    data_bank_deposit
                )

                if exist_bank_deposit != []:
                    return Err(
                        f"Payment_with_reference_{exist_bank_deposit[0].reference_bankfeed}_and_station_{exist_bank_deposit[0].name}_already_exists_in_year_{str(exist_bank_deposit[0].year)}"
                    )

                bank_deposit_repository.deposit_add(data_bank_deposit)

                payment_repository = PaymentRepository(session_manager.session)
                payment_repository.payment_add(data_payment)

                try:
                    logger.info(f"payment_id Guardado: {data_payment.payment_id}")
                    payment_result = payment_repository.get_payment_id(data_payment.payment_id)
                    payment_result = fill_domain_payment(payment_result)
                    bank_deposit_result = bank_deposit_repository.get_payment_id(
                        data_bank_deposit.bank_deposit_id
                    )
                    bank_deposit_result = fill_domain_bank_deposit(bank_deposit_result)

                    payments.append(payment_result)
                    bank_deposit_out = bank_deposit_result

                    logger.info(f" new payment: {json.dumps(payment_result, indent=4, default=str)}")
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

    logger.info("Data OUT:%s", json.dumps(result_data, indent=4, ensure_ascii=False))

    return Ok(result_data)

@register_action("billing-collect.payment-invoice-application-report.get.in")
def get_payment_invoie_application_report(data, context):
    # 1 comprobacion de que se recibe la info y el evento correctamente
    logger.debug("Aplicacion de pago: Reporte de aplicaciones de pago")
    payment_id = data.get("payment_id", None)
    if payment_id is None:
        return Err(ErrorCode.INVALID_DATA.value)
    try:
        payment_id = UUID(payment_id)
    except:
        logger.error("Aplicacion de pago: El id de pago no es un uuid valido")
        return Err(ErrorCode.INVALID_DATA.value)
    logger.debug(f"Aplicacion de pago: payment_id: {payment_id}")
    # 2 comprobar que se puede consultar la base de datos con el id recibido
    try:
        with SessionManager() as session_manager:
            payment_invoice_repo = RelationshipPaymentInvoiceRepository(session=session_manager.session)
            payment_data, payment_invoice = payment_invoice_repo.get_payment_application_report(payment_id)
            payment_invoice = [deep_type_to_string(r) for r in payment_invoice]

            totals = {
                "amount_sum": Decimal("0.0"),
                "iva_sum": Decimal("0.0"),
                "total_sum": Decimal("0.0"),
            }
            for item in payment_invoice:
                totals["amount_sum"] += Decimal(item.get("amount_related", "0.0"))
                totals["iva_sum"] += Decimal(item.get("amount_tax", "0.0"))
                totals["total_sum"] += Decimal(item.get("amount_total", "0.0"))

            result = {"payment": payment_data, "payment_invoice": payment_invoice, "totals": deep_type_to_string(totals)}
    except Exception as ex:
        logger.error(f"Aplicacion de pago: Error de base de datos: {ex}")
        return Err(f"Error en generacion de reporte de aplicaciones: {ex}")
    return Ok(result)
