import logging
from result import Ok, Err
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.repositories.payment_supplement.payment_supplement import PaymentComplementRepository
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository as CatalogCatTaxesRepository
from domain.utils.validatium.src.handle_flag import handle_flag
from application.events_manager import DOMAIN_EVENTS
from domain.utils.constants import Features
from domain.repositories.integration.payment_receipt import PaymentReceiptRepository

logger = logging.getLogger(__name__)

SENDING_PAYMENT_SUPPLEMENT_MESSAGE = "REP: Sending payment supplement info to multipac"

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
            repository_receipt = PaymentReceiptRepository(None, session_manager)
            paymment_complement_id = data.get("payment_complement_id", None)
            if paymment_complement_id is None:
                return Ok({"error": "payment_complement_id not provided"})
            result = repository.internal_cancelation_payment_complement(paymment_complement_id)
            repository_receipt.update_payment_receipt(paymment_complement_id)
            return Ok(result)
    except Exception as e:
        logger.error(
            f"\nError at internal_cancelation_payment_complement action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}
    
@register_action("billing-collect.change-status-complement.update.in")
def update_change_status_payment_complement(data, context):
    try:
        with SessionManager() as session_manager:
            repository = PaymentComplementRepository(session_manager)
            payment_complement_id = data.get("complement_id", None)
            status_process = data.get("status", None)
            if payment_complement_id is None:
                return Ok({"error": "No se encontro complemento de pago"}) 

            result = repository.update_change_status(payment_complement_id, status_process)
            return Ok(result)
    except Exception as e:
        logger.error(f"\nError update_change_status_complement: {str(e)}, data: {data}\n")
        return {str(e)}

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
            repository_receipt = PaymentReceiptRepository(None, session_manager)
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
            repository_receipt.update_payment_receipt(paymment_supplement_id)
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

def _validate_payment_supplement_data(data):
    """Validate input data for payment supplement creation."""
    customer_id = data.get("customer_id", None)
    subsidiary_id = data.get("subsidiary_id", None)
    company_id = data.get("company_id", None)
    payments = data.get("payments", None)
    
    if customer_id is None:
        return {"error": "Customer id not provided"}
    if subsidiary_id is None:
        return {"error": "Subsidiary id not provided"}
    if company_id is None:
        return {"error": "Company id not provided"}
    if payments is None:
        return {"error": "Payments not provided"}
    
    for payment in payments:
        if payment.get("invoices_ids", None) is None:
            return {"error": "Invoices ids not provided at one or more payments"}
    
    return None

def _handle_domain_events_for_direct_event(context, result, repository, payment_supplement_id):
    """Handle domain events when context event is direct payment supplement creation."""
    logger.info(SENDING_PAYMENT_SUPPLEMENT_MESSAGE)
    DOMAIN_EVENTS[context["event"]][0]["data"] = result
    repository.update_payment_supplement_to_pending(payment_supplement_id)

def _find_payment_supplement_event_index(context):
    """Find the index of payment supplement event in domain events."""
    for i, event in enumerate(DOMAIN_EVENTS[context["event"]]):
        if event["event"] == "billing-collect.create-payment-supplement.created.out":
            return i
    return -1

def _handle_domain_events_for_other_events(context, result, repository, payment_supplement_id):
    """Handle domain events when context event is not direct payment supplement creation."""
    index_of_event = _find_payment_supplement_event_index(context)
    
    if index_of_event >= 0:
        logger.info(SENDING_PAYMENT_SUPPLEMENT_MESSAGE)
        DOMAIN_EVENTS[context["event"]][index_of_event]["data"] = result
        repository.update_payment_supplement_to_pending(payment_supplement_id)
    else:
        logger.info(SENDING_PAYMENT_SUPPLEMENT_MESSAGE)
        DOMAIN_EVENTS[context["event"]].append(
            {"event": "billing-collect.create-payment-supplement.created.out", "data": result}
        )
        repository.update_payment_supplement_to_pending(payment_supplement_id)

def _process_domain_events(context, result, repository, payment_supplement_id, dont_send_to_multipac, payment_supplement_group):
    """Process domain events based on conditions."""
    if dont_send_to_multipac or not payment_supplement_group:
        logger.info(f"REP: Payment Supplement with id {payment_supplement_id} will not be sent to multipac")
        return
    
    if context["event"] == "billing-collect.create-payment-supplement.create.in":
        _handle_domain_events_for_direct_event(context, result, repository, payment_supplement_id)
    else:
        _handle_domain_events_for_other_events(context, result, repository, payment_supplement_id)
    
    logger.info(f"REP: Payment Supplement with id {payment_supplement_id} has been sent to multipac")

@register_action("billing-collect.create-payment-supplement.create.in")
def create_payment_supplement(data, context, dont_create_supplement_group=False):
    try:
        with SessionManager() as session_manager:
            logger.info(f"REP: Creating payment supplement")
            
            flag = handle_flag(Features.FEATURE_FLAG_CREATE_PAYMENT_SUPPLEMENT.value)
            if not flag:
                raise Exception("REP: Feature flag for create_payment_supplement is disabled")
            
            logger.info("REP: Feature flag for create_payment_supplement is enabled")
            
            validation_error = _validate_payment_supplement_data(data)
            if validation_error:
                return Ok(validation_error)
            
            repository = PaymentComplementRepository(session_manager)
            payments = data.get("payments")
            customer_id = data.get("customer_id")
            subsidiary_id = data.get("subsidiary_id")
            company_id = data.get("company_id")
            
            result = repository.create_payment_supplement(
                payments, customer_id, subsidiary_id, company_id, context,
                dont_create_supplement_group=dont_create_supplement_group
            )
            
            if result.get("error") is not None:
                raise Exception(result["error"])
            
            dont_send_to_multipac = result.pop("dont_send_to_multipac", False)
            payment_supplement_id = result.get("payment_supplement", {}).get("payment_supplement_id", None)
            payment_supplement_group = result.get("payment_supplement_group", None)
            
            if not payment_supplement_group:
                logger.warning("REP: Payment supplement group not created, will not be sent to multipac")
            
            _process_domain_events(context, result, repository, payment_supplement_id, dont_send_to_multipac, payment_supplement_group)
            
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
            payment_supplements = []
            for payment_supplement_id in payment_supplement_ids:
                result = repository.send_payment_supplement_from_pue_invoice(payment_supplement_id, context)
                if result.get("error") is not None:
                    logger.error(f"Error sending payment supplement {payment_supplement_id}: {result['error']}")
                    continue
                payment_supplements.append(result)
            DOMAIN_EVENTS[context["event"]][0]["data"] = {"payment_supplements": payment_supplements}
            return Ok("Payment supplements sent successfully")
    except Exception as e:
        logger.error(
            f"\nError at send_payment_supplement_from_pue_invoice action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.get-banking-institutions-for-supplement-group.list.in")
def get_banking_institutions_for_supplement_group(data, context):
    try:
        with SessionManager() as session_manager:
            repository = PaymentComplementRepository(session_manager)
            result = repository.get_banking_institutions_for_supplement_group()
            return Ok(result)
    except Exception as e:
        logger.error(
            f"\nError at get_banking_institutions_for_supplement_group action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.group-payment-supplement-by-customer.create.in")
def create_payment_supplement_group_by_customer(data, context):
    try:
        with SessionManager() as session_manager:
            data_set = data.get("data", None)
            if data_set is None:
                return {"error": "Data not provided"}
            repository = PaymentComplementRepository(session_manager)
            result = repository.create_payment_supplement_group_by_customer(data_set, context)
            folios_interfactura = result.get("folios_interfactura", [])
            domain_event_payload_out = result.get("data", {})
            if domain_event_payload_out.get("error") is not None:
                return Ok(domain_event_payload_out)
            DOMAIN_EVENTS[context["event"]][0]["data"] = domain_event_payload_out
            return Ok({"folios": folios_interfactura})
    except Exception as e:
        logger.error(
            f"\nError at create_payment_supplement_group_by_customer action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.group-payment-supplement-by-payment.create.in")
def create_payment_supplement_group_by_payment(data, context):
    try:
        with SessionManager() as session_manager:
            data_set = data.get("data", None)
            if data_set is None:
                return {"error": "Data not provided"}
            repository = PaymentComplementRepository(session_manager)
            result = repository.create_payment_supplement_group_by_payment(data_set, context)
            folios_interfactura = result.get("folios_interfactura", [])
            domain_event_payload_out = result.get("data", {})
            if domain_event_payload_out.get("error") is not None:
                return Ok(domain_event_payload_out)
            DOMAIN_EVENTS[context["event"]][0]["data"] = domain_event_payload_out
            return Ok({"folios": folios_interfactura})
    except Exception as e:
        logger.error(
            f"\nError at create_payment_supplement_group_by_payment action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}

@register_action("billing-collect.payment-supplement.updated-xml.in")
def update_payment_supplement_for_resend(data, context):
    try:
        with SessionManager() as session_manager:
            repository = PaymentComplementRepository(session_manager)
            payment_supplement_id = data.get("payment_supplement_id", None)
            xml = data.get("xml", None)
            if payment_supplement_id is None:
                return {"error": "payment_supplement_id not provided"}
            if xml is None:
                return {"error": "xml not provided"}
            result = repository.update_payment_supplement_to_pending(payment_supplement_id, update_only=True)
            if result.get("error") is not None:
                return result
            DOMAIN_EVENTS[context["event"]][0]["data"] = {"xml": xml, "payment_supplement_id": payment_supplement_id}
            return Ok(result)
    except Exception as e:
        logger.error(
            f"\nError at update_payment_supplement_for_resend action: {str(e)}, data: {data}\n"
        )
        return {"error": str(e)}
    