import pendulum
from uuid_extensions import uuid7
# from application.actions.payments.payments_action import payment_create_in
from domain.utils.constants import TZ
from domain.utils.status_enums import PagosCopan, Taxes
from result import Err
import logging

logger = logging.getLogger(__name__)

def build_payment_data(data, kwargs):
    payment = {}

    try:
        payment_id = str(uuid7())
        banking_institution_id = data.get("cat_banking_institution_id", "")
        payment = {
            "payment_id": payment_id,
            "customer_id": data.get("customer_id", ""),
            "subsidiary_id": data.get("subsidiary_id", ""),
            "company_id": data.get("company_id", ""),
            "total_amount": data.get("total_amount", ""),
            "subtotal_amount": data.get("total_amount", ""),
            "cat_tax_id": Taxes.SIN_IVA.value,
            "tax_amount": "0",
            "financial_expense": "",
            "retention": "",
            "bank_account": data.get("bank_account", ""),
            "bank_link": data.get("bank_link", ""),
            "serial_number": data.get("serial_number", ""),
            "description": data.get("concept", ""),
            "cat_formapago_sat_id": data.get("cat_formapago_sat_id", ""),
            "cat_banking_institution_id": banking_institution_id,
            "cat_moneda_sat_id": data.get("cat_moneda_sat_id", ""),
            "customers_reference_key": data.get("customers_reference_key", ""),
            "reference_bankfeed": data.get("reference_bankfeed", ""),
            "object_status_id": PagosCopan.CREADO.value,
            "payment_date": data.get("date_association", ""),
            "created_by": kwargs.get("email", ""),
            "created_at": pendulum.now(TZ),
            "financial_expense_apply": data.get("financial_expense_apply", ""),
            "bank_deposit_id": data.get("bank_deposit_id", ""),
            "cat_concept_payment_id": "",
        }

        result = [] # payment_create_in(payment, kwargs)
    except Exception as e:
        msjError = (
            "Error al procesar el pago nuevo: "
            + str(data.get("ID", "sin ID"))
            + ". Error: "
            + str(e)
        )
        logger.error(msjError)
        return Err(msjError)

    return result
