import datetime
from decimal import Decimal
import logging
from result import Err, Ok
from application.actions.custom_action import register_action
from application.actions.payments.portal_payments_acction import filter_bank_deposit_fields
from application.events_manager import DOMAIN_EVENTS
from domain.repositories.customer.customers import CustomerRepository
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment
from domain.repositories.payments.payments import BankDepositRepository, IdentifiedPaymentsRepository
from domain.repositories.payments.payment_bank_deposit import PaymentBankDepositRepository
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("accounting.bankfeed-payment.created.out")
def create_bank_deposit_payment(data, context):
    try:
        bank_deposit = BankDeposit(**data)
        payment = Payment(**data)
        payment.description = bank_deposit.concept
        payment.payment_date = bank_deposit.bank_deposit_date

        customer_id = None 
        cat_tax_id = None

        with SessionManager() as session_manager:
            
            pb_repo = PaymentBankDepositRepository(session_manager.session)
            already_assigned_msg = pb_repo.payment_bankdeposit_has_customer(payment.payment_id, bank_deposit.bank_deposit_id)

            if already_assigned_msg:
                logger.error(f"{already_assigned_msg}")
                return Err(already_assigned_msg)

            identified_payment_repo = IdentifiedPaymentsRepository(session_manager.session)
            customer_repo = CustomerRepository(session_manager)
            cat_tax_repository = CatTaxesRepository(None, session_manager)
            
            existing_payments = identified_payment_repo.exist_payment_in_identified_payments(
                session_manager.session, payment
            )

            logger.info(f"Existing payments found: {existing_payments}")

            if not existing_payments:
                msg = (
                    f"No se encontraron pagos identificados para la referencia SAP "
                    f"{payment.reference_bankfeed} (monto {payment.total_amount}, fecha {payment.payment_date})."
                )
                logger.error(msg)
                return Err(msg)
            
            if existing_payments:
                customer_short_names = {p.customer_short_name for p in existing_payments}
                cat_concept_payment_id = existing_payments[0].cat_concept_payment_id
                cat_formapago_sat_id = existing_payments[0].cat_formapago_sat_id

                if len(customer_short_names) == 1:
                    customer_short_name = customer_short_names.pop()
                    customer_id = customer_repo.exist_customer_by_short_name(customer_short_name)
                    cat_tax_id = cat_tax_repository.get_cat_tax_id_by_tax_percentage(
                        existing_payments[0].tax_percentage
                    )

                    user_email = context.get("email")
                    
                    identified_payment_repo.assign_payment_id_to_first_identified(
                        payment.payment_id,
                        existing_payments,
                        user_email
                    )

            if customer_id:
                payment.customer_id = customer_id
                payment.cat_tax_id = cat_tax_id

                subtotal = Decimal(payment.total_amount) / (1 + (existing_payments[0].tax_percentage / 100))
                iva_amount = Decimal(payment.total_amount) - subtotal

                payment.subtotal_amount = round(subtotal, 2)
                payment.tax_amount = round(iva_amount, 2)
                payment.balance = round(Decimal(payment.total_amount), 2)
                payment.cat_formapago_sat_id = cat_formapago_sat_id
                payment.cat_concept_payment_id = cat_concept_payment_id
                payment.updated_at = datetime.datetime.now()
                payment.updated_by = context.get("email")

            if not payment.balance or Decimal(str(payment.balance).strip() or '0') == 0:
                payment.balance = round(Decimal(payment.total_amount), 2)

            logger.debug(f"Creating bank deposit with data: {bank_deposit.model_dump(mode='json')}")
            logger.debug(f"Creating payment with data: {payment.model_dump(mode='json')}")

            partial_payment_data = {}
            
            if customer_id:
                bank_deposit_dict = filter_bank_deposit_fields(bank_deposit.model_dump(mode="json"))
                partial_payment_data = {
                    "payment": [
                        {
                            "payment_id": str(payment.payment_id),
                            "total_amount": str(payment.total_amount),
                            "subtotal_amount": str(payment.subtotal_amount),
                            "tax_amount": str(payment.tax_amount),
                            "financial_expense": str(payment.financial_expense),
                            "cat_moneda_sat_id": str(payment.cat_moneda_sat_id),
                            "bank_account": str(payment.bank_account),
                            "bank_link": str(payment.bank_link),
                            "cat_banking_institution_id": str(payment.cat_banking_institution_id),
                            "reference_bankfeed": str(payment.reference_bankfeed),
                            "serial_number": str(payment.serial_number),
                            "payment_date": str(payment.payment_date),
                            "description": str(payment.description),
                            "bank_deposit_id": str(bank_deposit.bank_deposit_id),
                            "cat_tax_id": str(payment.cat_tax_id),
                            "customer_id": str(customer_id),
                            "cat_formapago_sat_id": str(cat_formapago_sat_id),
                            "cat_concept_payment_id": str(cat_concept_payment_id),
                        }
                    ],
                    "bank_deposit": bank_deposit_dict
                }

                logger.info(f"Ejecutando partial_payment_create_in con: {partial_payment_data}")
                DOMAIN_EVENTS[context["event"]].append(
                    {
                        'event': 'billing-collect.partial-payment.created.out',
                        'data': partial_payment_data
                    }
                )

        return Ok("payment_created")
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
