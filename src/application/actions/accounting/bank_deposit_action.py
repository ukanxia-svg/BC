import datetime
from decimal import Decimal
import logging
from result import Err, Ok
from application.actions.custom_action import register_action
from application.events_manager import DOMAIN_EVENTS
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.repositories.customer.customers import CustomerRepository
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment
from domain.repositories.payments.payments import BankDepositRepository, IdentifiedPaymentsRepository, PaymentRepository
from domain.repositories.payments.payment_bank_deposit import PaymentBankDepositRepository
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.utils.status_enums import PagosCopan
from infrastructure.session_manager import SessionManager
from services.bank_deposit import filter_bank_deposit_fields

logger = logging.getLogger(__name__)

@register_action("accounting.bankfeed-payment.created.out")
def create_bank_deposit_payment(data, context):
    try:
        bank_deposit = BankDeposit(**data)
        payment = Payment(**data)
        payment.description = bank_deposit.concept
        payment.payment_date = bank_deposit.bank_deposit_date

        customer_id: str | None = None
        cat_tax_id: str | None = None
        cat_concept_payment_id: str | None = None
        cat_formapago_sat_id: str | None = None

        bucket = "accounting.bankfeed-payment.created.out"
        DOMAIN_EVENTS.setdefault(bucket, [])
        DOMAIN_EVENTS[bucket].clear()

        with SessionManager() as session_manager:

            pb_repo = PaymentBankDepositRepository(session_manager.session)
            already_assigned_msg = pb_repo.payment_bankdeposit_has_customer(
                payment.payment_id, bank_deposit.bank_deposit_id
            )
            if already_assigned_msg:
                logger.error("%s", already_assigned_msg)
                return Err(already_assigned_msg)

            identified_payment_repo = IdentifiedPaymentsRepository(session_manager.session)
            customer_repo = CustomerRepository(session_manager)
            cat_tax_repository = CatTaxesRepository(CatTaxes, session_manager)
            payment_repo = PaymentRepository(session_manager.session)
            bank_deposit_repo = BankDepositRepository(session_manager.session)

            existing_payments = identified_payment_repo.exist_payment_in_identified_payments(
                session_manager.session, payment
            ) or []

            logger.info("Existing payments found: %s", existing_payments)

            if existing_payments:
                cat_concept_payment_id = getattr(existing_payments[0], "cat_concept_payment_id", None)
                cat_formapago_sat_id = getattr(existing_payments[0], "cat_formapago_sat_id", None)

                customer_short_names = {getattr(p, "customer_short_name", None) for p in existing_payments if getattr(p, "customer_short_name", None)}
                if len(customer_short_names) == 1:
                    short_name = next(iter(customer_short_names))
                    customer_id = customer_repo.exist_customer_by_short_name(short_name)
                    tax_percent = getattr(existing_payments[0], "tax_percentage", 0) or 0
                    cat_tax_id = cat_tax_repository.get_cat_tax_id_by_tax_percentage(tax_percent)

                    user_email = context.get("email")
                    identified_payment_repo.assign_payment_id_to_first_identified(
                        payment.payment_id, existing_payments, user_email
                    )

            if customer_id:
                bank_deposit.customer_id = customer_id
                bank_deposit.updated_by = context.get("email")
                bank_deposit.updated_at = datetime.datetime.now()
                bank_deposit.cat_formapago_sat_id = cat_formapago_sat_id
                bank_deposit.object_status_id = PagosCopan.ASOCIADO.value

                payment.customer_id = customer_id
                payment.cat_tax_id = cat_tax_id

                tax_percent = getattr(existing_payments[0], "tax_percentage", 0) if existing_payments else 0
                try:
                    subtotal = Decimal(payment.total_amount) / (1 + (Decimal(tax_percent) / 100))
                except Exception:
                    subtotal = Decimal(payment.total_amount)

                iva_amount = Decimal(payment.total_amount) - subtotal

                payment.subtotal_amount = round(subtotal, 2)
                payment.tax_amount = round(iva_amount, 2)
                payment.balance = round(Decimal(payment.total_amount), 2)
                if cat_formapago_sat_id:
                    payment.cat_formapago_sat_id = cat_formapago_sat_id
                if cat_concept_payment_id:
                    payment.cat_concept_payment_id = cat_concept_payment_id
                payment.updated_at = datetime.datetime.now()
                payment.updated_by = context.get("email")
                payment.object_status_id = PagosCopan.SIN_APLICAR.value

                sess = session_manager.session

                db_deposit = sess.get(BankDeposit, bank_deposit.bank_deposit_id)
                if db_deposit is None:
                    bank_deposit_repo.deposit_add(bank_deposit)
                else:
                    db_deposit.customer_id = bank_deposit.customer_id
                    db_deposit.updated_by = bank_deposit.updated_by
                    db_deposit.updated_at = bank_deposit.updated_at
                    db_deposit.cat_formapago_sat_id = bank_deposit.cat_formapago_sat_id
                    db_deposit.object_status_id = bank_deposit.object_status_id

                db_payment = sess.get(Payment, payment.payment_id)
                if db_payment is None:
                    payment_repo.payment_add(payment)
                else:
                    db_payment.customer_id = payment.customer_id
                    db_payment.cat_tax_id = payment.cat_tax_id
                    db_payment.subtotal_amount = payment.subtotal_amount
                    db_payment.tax_amount = payment.tax_amount
                    db_payment.balance = payment.balance
                    db_payment.cat_formapago_sat_id = payment.cat_formapago_sat_id if cat_formapago_sat_id else None
                    db_payment.cat_concept_payment_id = payment.cat_concept_payment_id if cat_concept_payment_id else None
                    db_payment.updated_at = payment.updated_at
                    db_payment.updated_by = payment.updated_by
                    db_payment.object_status_id = payment.object_status_id

            if not payment.balance or Decimal(str(payment.balance).strip() or "0") == 0:
                payment.balance = round(Decimal(payment.total_amount), 2)

            logger.debug("Creating bank deposit with data: %s", bank_deposit.model_dump(mode="json"))
            logger.debug("Creating payment with data: %s", payment.model_dump(mode="json"))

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
                            "cat_tax_id": str(payment.cat_tax_id) if payment.cat_tax_id else "",
                            "customer_id": str(customer_id),
                            "cat_formapago_sat_id": str(cat_formapago_sat_id) if cat_formapago_sat_id else "",
                            "cat_concept_payment_id": str(cat_concept_payment_id) if cat_concept_payment_id else "",
                        }
                    ],
                    "bank_deposit": bank_deposit_dict,
                }

                bucket = "accounting.bankfeed-payment.created.out"
                DOMAIN_EVENTS.setdefault(bucket, [])
                item = {
                    "event": "billing-collect.partial-payment.created.out",
                    "data": partial_payment_data,
                    "model_class": "PartialPaymentPayload",
                }
                logger.info("Encolando evento en %s: %s", bucket, item["event"])
                DOMAIN_EVENTS[bucket].append(item)
            else:
                DOMAIN_EVENTS.setdefault("accounting.bankfeed-payment.created.out", [])
                logger.info("No hay customer_id: no se encolan eventos para %s", bucket)

        return Ok("payment_created")

    except Exception as e:
        logger.exception("create_bank_deposit_payment failed")
        return Err(f"Unexpected error: {str(e)}")