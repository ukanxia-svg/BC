import logging
from result import Ok, Err
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.repositories.payment_supplement.payment_supplement import PaymentComplementRepository
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository as CatalogCatTaxesRepository
from domain.utils.validatium.src.handle_flag import handle_flag
from application.events_manager import DOMAIN_EVENTS
from domain.utils.constants import Features

logger = logging.getLogger(__name__)

@register_action("billing-collect.get-payments-complement.list.in")
def get_payments_complement(data, context):
    try:
        with SessionManager() as session_manager:
            filters = data.get("search_parameters", None)
            repository = PaymentComplementRepository(session_manager)
            result = repository.get_payments_complement(filters)
            return Ok(result)
    except Exception as e:
        logger.error(
            f"\nError at get_payments_complement action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.get-pue-invoices.list.in")
def get_pue_invoices(data, context):
    try:
        with SessionManager() as session_manager:
            repository = PaymentComplementRepository(session_manager)
            filters = data.get("search_parameters", {})
            result = repository.get_pue_invoices(filters)
            return Ok(result)
    except Exception as e:
        logger.error(
            f"\nError at get_pue_invoices action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.update-invoices-ppd.update.in")
def update_invoices_ppd(data, context):
    try:
        with SessionManager() as session_manager:
            repository = PaymentComplementRepository(session_manager)
            invoice_ids = data.get("invoice_ids", [])
            result = repository.update_invoices_ppd(invoice_ids, context)
            return Ok(result)
    except Exception as e:
        logger.error(
            f"\nError at update_invoices_ppd action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.internal-cancelation-payment-complement.update.in")
def internal_cancelation_payment_complement(data, context):
    try:
        with SessionManager() as session_manager:
            repository = PaymentComplementRepository(session_manager)
            paymment_complement_id = data.get("payment_complement_id", None)
            if paymment_complement_id is None:
                return Ok({"error": "payment_complement_id not provided"})
            result = repository.internal_cancelation_payment_complement(paymment_complement_id)
            return Ok(result)
    except Exception as e:
        logger.error(
            f"\nError at internal_cancelation_payment_complement action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.get-related-invoices-payment-complement.list.in")
def get_related_invoices_payment_complement(data, context):
    try:
        with SessionManager() as session_manager:
            repository = PaymentComplementRepository(session_manager)
            paymment_complement_id = data.get("payment_complement_id", None)
            if paymment_complement_id is None:
                return Ok({"error": "payment_complement_id not provided"})
            result = repository.get_related_invoices_payment_complement(paymment_complement_id)
            return Ok(result)
    except Exception as e:
        logger.error(
            f"\nError at get_related_invoices_payment_complement action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.cancelation-request-payment-supplement.update.in")
def cancelation_request_payment_supplement(data, context):
    try:
        with SessionManager() as session_manager:
            repository = PaymentComplementRepository(session_manager)
            paymment_supplement_id = data.get("payment_supplement_id", None)
            cancelation_reason = data.get("cancelation_reason", None)
            if paymment_supplement_id is None:
                return Ok({"error": "payment_supplement_id not provided"})
            result = None
            if cancelation_reason == "01":
                substitute_paymment_supplement_id = data.get("substitute_payment_supplement_id", None)
                if substitute_paymment_supplement_id is None:
                    return Ok({"error": "substitute_payment_supplement_id not provided"})
                result = repository.cancelation_request_with_substitution(
                    paymment_supplement_id,
                    substitute_paymment_supplement_id,
                    context
                )
            elif cancelation_reason == "02":
                result = repository.cancelation_request_without_substitution(
                    paymment_supplement_id,
                    context
                )
            else:
                return Ok({"error": f"Invalid cancelation reason: {cancelation_reason}"})
            return Ok(result)
    except Exception as e:
        logger.error(
            f"\nError at cancelation_request_payment_supplement action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.get-supplements-for-cancelation-with-substitution.list.in")
def get_supplements_for_cancelation_with_substitution(data, context):
    try:
        with SessionManager() as session_manager:
            repository = PaymentComplementRepository(session_manager)
            selected_supplement = data.get("selected_supplement", None)
            dates = data.get("dates", {})
            if selected_supplement is None:
                return Ok({"error": "PaymentSupplement not provided"})
            result = repository.get_supplements_for_cancelation_with_substitution(selected_supplement, dates)
            return Ok(result)
    except Exception as e:
        logger.error(
            f"\nError at get_supplements_for_cancelation_with_substitution action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.create-payment-supplement.create.in")
def create_payment_supplement(data, context, dont_create_supplement_group=False):
    try:
        with SessionManager() as session_manager:
            logger.info(f"REP: Creating payment supplement")
            flag = handle_flag(Features.FEATURE_FLAG_CREATE_PAYMENT_SUPPLEMENT.value)
            if not flag:
                raise Exception("REP: Feature flag for create_payment_supplement is disabled") 
            logger.info("REP: Feature flag for create_payment_supplement is enabled")
            repository = PaymentComplementRepository(session_manager)
            payments = data.get("payments", None)
            customer_id = data.get("customer_id", None)
            subsidiary_id = data.get("subsidiary_id", None)
            company_id = data.get("company_id", None)
            if customer_id is None:
                return Ok({"error": "Customer id not provided"})
            if subsidiary_id is None:
                return Ok({"error": "Subsidiary id not provided"})
            if company_id is None:
                return Ok({"error": "Company id not provided"})
            if payments is None:
                return Ok({"error": "Payments not provided"})
            for payment in payments:
                if payment.get("invoices_ids", None) is None:
                    return Ok({"error": "Invoices ids not provided at one or more payments"})
            result = repository.create_payment_supplement(payments, customer_id, subsidiary_id, company_id, context, dont_create_supplement_group=dont_create_supplement_group)
            if result.get("error") is not None:
                raise Exception(result["error"])
            dont_send_to_multipac = result.pop("dont_send_to_multipac", False)
            payment_supplement_id = result.get("payment_supplement", {}).get("payment_supplement_id", None)
            payment_supplement_group = result.get("payment_supplement_group", None)
            if not payment_supplement_group:
                logger.warning("REP: Payment supplement group not created, will not be sent to multipac")
            if not dont_send_to_multipac and payment_supplement_group is not None:
                if context["event"] == "billing-collect.create-payment-supplement.create.in":
                    logger.info("REP: Sending payment supplement info to multipac")
                    DOMAIN_EVENTS[context["event"]][0]["data"] = result
                    repository.update_payment_supplement_to_pending(payment_supplement_id)
                else:
                    domain_events_includes_payment_supplement_event = False
                    index_of_event = -1
                    for i, event in enumerate(DOMAIN_EVENTS[context["event"]]):
                        if event["event"] == "billing-collect.create-payment-supplement.created.out":
                            domain_events_includes_payment_supplement_event = True
                            index_of_event = i
                            break
                    if domain_events_includes_payment_supplement_event:
                        logger.info("REP: Sending payment supplement info to multipac")
                        DOMAIN_EVENTS[context["event"]][index_of_event]["data"] = result
                        repository.update_payment_supplement_to_pending(payment_supplement_id)
                    else:
                        logger.info("REP: Sending payment supplement info to multipac")
                        DOMAIN_EVENTS[context["event"]].append(
                            {"event": "billing-collect.create-payment-supplement.created.out", "data": result}
                        )
                        repository.update_payment_supplement_to_pending(payment_supplement_id)
            if dont_send_to_multipac or not payment_supplement_group:
                logger.info(f"REP: Payment Supplement with id {payment_supplement_id} will not be sent to multipac")
            else:
                logger.info(f"REP: Payment Supplement with id {payment_supplement_id} has been sent to multipac")
        return Ok(result)
    except Exception as e:
        logger.error(
            f"\nError at create_payment_supplement action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.send-payment-supplement-from-pue-invoice.create.in")
def send_payment_supplement_from_pue_invoice(data, context):
    try:
        with SessionManager() as session_manager:
            repository = PaymentComplementRepository(session_manager)
            payment_supplement_ids = data.get("payment_supplement_ids", [])
            if not payment_supplement_ids:
                raise Exception("No payment supplement IDs provided")
            for payment_supplement_id in payment_supplement_ids:
                result = repository.send_payment_supplement_from_pue_invoice(payment_supplement_id, context)
                if result.get("error") is not None:
                    continue
                DOMAIN_EVENTS[context["event"]][0]["data"] = result
            return Ok("Payment supplements sent successfully")
    except Exception as e:
        logger.error(
            f"\nError at send_payment_supplement_from_pue_invoice action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}