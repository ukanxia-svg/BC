import json
import logging
from decimal import Decimal
from result import Err, Ok

from application.actions.custom_action import register_action
from application.actions.payments.payments_action import execute_action
from domain.entities.filter import FilterBilling
from domain.repositories.payments.payments import (IdentifiedPaymentsRepository, PaymentRepository, 
                                                   RelationshipPaymentInvoiceRepository)
from domain.utils.constants import (SOCIETY_DEFAULT)
from domain.utils.replace_to_str import replace_to_str
from domain.utils.response_message import ErrorMessage
from domain.utils.responses import Pagination, ResponseInvoice, ResponsePayment
from domain.utils.validations_requests import parse_request_payment_invoice_list
from infrastructure.session_manager import SessionManager
from infrastructure.session_transaction import session_transaction

logger = logging.getLogger(__name__)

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
