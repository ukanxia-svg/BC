import logging

import pendulum
from result import Err, Ok

from application.actions.custom_action import register_action
from application.actions.payments.payments_action import (
    filter_bank_deposit_fields,
)
from application.events_manager import DOMAIN_EVENTS
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment
from domain.repositories.base_repository import BaseRepository
from domain.repositories.payments.payments import PaymentRepository, BankDepositRepository
from domain.utils.constants import TZ, ErrorCode, Subsidiaries
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("billing-collect.new-transfer-response.create.in")
def get_response_new_transfer(data, context):
    """
    Action to handle the response of a new transfer creation. update external_id
    """
    logger.info("Processing new transfer response with data: %s", data)

    if not data:
        return Err(ErrorCode.WITHOUT_INFORMATION)
    
    payment_id = data.get("payment_id")
    bank_deposit_id = data.get("bank_deposit_id")

    try:
        with SessionManager() as session_manager:
            repository = BaseRepository(session_manager.session, BankDeposit)
            payment_repository = PaymentRepository(session_manager.session)
            bank_deposit_repository = BankDepositRepository(session_manager)
            payment_data = payment_repository
            bank_deposit = BankDeposit(**data)
            bank_deposit.sanitized_data = deep_type_to_string(bank_deposit.dict())
            bank_deposit.updated_at = pendulum.now(TZ)
            bank_deposit.updated_by = pendulum.now(TZ)

            repository.add(bank_deposit)

        return Ok(bank_deposit)
    except Exception as e:
        logger.error("Error processing new transfer response: %s", str(e))
        return Err(ErrorCode.INTERNAL_ERROR)
    finally:
        logger.info("Finished processing new transfer response.")