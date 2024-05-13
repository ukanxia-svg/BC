import logging
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment
from domain.repositories.payments.payments import BankDepositRepository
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

            logger.info(f"bank_deposit: {bank_deposit}")
            repository.deposit_add(bank_deposit)

            logger.info(f"payment: {payment}")
            repository.deposit_add(payment)

        return Ok("payment_created")
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
