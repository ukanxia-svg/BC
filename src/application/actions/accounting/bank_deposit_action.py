import logging
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.repositories.customer.customers import CustomerRepository
from domain.utils.constants import Subsidiaries
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment
from domain.repositories.payments.payments import BankDepositRepository, IdentifiedPaymentsRepository
from infrastructure.session_manager import SessionManager

from uuid_extensions import uuid7

logger = logging.getLogger(__name__)


@register_action("accounting.bankfeed-payment.created.out")
def create_bank_deposit_payment(data, context):
    try:
        bank_deposit = BankDeposit(**data)
        payment = Payment(**data)
        payment.description = bank_deposit.concept
        payment.payment_date = bank_deposit.bank_deposit_date

        with SessionManager() as session_manager:
            repository = BankDepositRepository(session_manager)
            identified_payment_repo = IdentifiedPaymentsRepository(session_manager)
            customer_repo = CustomerRepository(session_manager.session)
            
            existing_payments = identified_payment_repo.exist_payment_in_identified_payments(
                session_manager.session, payment
            )
            
            if existing_payments:

                customer_short_names = {p.customer_short_name for p in existing_payments}

                if len(customer_short_names) == 1:
                    customer_short_name = customer_short_names.pop()
                    
                    customer_id = customer_repo.exist_customer_by_short_name(customer_short_name)

                    if customer_id:
                        payment.customer_id = customer_id

            logger.info(f"bank_deposit: {bank_deposit}")
            repository.deposit_add(bank_deposit)

            logger.info(f"payment: {payment}")
            repository.deposit_add(payment)

        return Ok("payment_created")
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
