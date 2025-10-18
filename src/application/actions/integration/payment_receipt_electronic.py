import logging
from domain.entities.filter import FilterPaymentReceipt
from domain.repositories.integration.payment_receipt import PaymentReceiptRepository
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.entities.integration.payment_receipt import PaymentReceipt 
from domain.utils.constants import ErrorCode
from uuid_extensions import uuid7
from result import Ok, Err
from domain.entities.invoice.invoices import Invoices
from domain.entities.payments.payments import Payment

logger = logging.getLogger(__name__)


@register_action("billing-collect.integration-payment-receipt.update.in")
def payment_receipt_apply(data, context):
    try:

        with SessionManager() as session_manager:
            repository = PaymentReceiptRepository(PaymentReceipt, session_manager)
            
            data_receipt = {
                "payment_id": data['payment_complement_integration'].get('payment_id'),
                "invoice_id": data['payment_complement_integration'].get('invoice_id'),
                "rel_id": data['payment_complement_integration'].get('rel_id'),
                "is_available": data['payment_complement_integration'].get('is_available'),
            }

            invoice = repository.get_data_by_id(Invoices,data_receipt.get("invoice_id"))
            payment = repository.get_data_by_id(Payment,data_receipt.get("payment_id"))

            if invoice is None or payment is None:
                logger.error(f"Pago o factura no encontrada pago:{data_receipt.get('payment_id')}  factura:{data_receipt.get('invoice_id')}")
                return Err(f"Pago o factura no encontrada pago:{data_receipt.get('payment_id')}  factura:{data_receipt.get('invoice_id')}")
            
            filter = FilterPaymentReceipt()
            filter.payment_id = data_receipt['payment_id']
            filter.invoice_id = data_receipt['invoice_id']
            filter.rel_id = data_receipt['rel_id']
            filter.is_available = data_receipt['is_available']

            result_validation = repository.get_payment_receipt(filter)

            exist_apply = False
            integration_payment_receipt_id = None

            for result in result_validation:
                exist_apply = True
                integration_payment_receipt_id = result["integration_payment_receipt_id"]
            if exist_apply: 
                filter.integration_payment_receipt_id = integration_payment_receipt_id
                repository.update_payment_receipt_apply(filter)
            else:
                data_receipt['integration_payment_receipt_id']  = uuid7()
                payment_receipt_instance = PaymentReceipt(**data_receipt)
                repository.insert(payment_receipt_instance)

            return Ok(f"changes accepted successful")

    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return Err(ErrorCode.UNEXPECTED_ERROR.value + str(e))


