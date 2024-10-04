from application.actions.custom_action import register_action
from domain.entities.filter import FilterBilling
from domain.repositories.catalogs.cat_concept_payment_repository import (
    ConceptPaymentRepository,
)
from result import Ok
from application.actions.custom_action import register_action
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager


@register_action("billing-collect.concept-payment.list.in")
def search_cat_concept_payment(_filters, context):
    filter_billing = FilterBilling(**_filters)
    with SessionManager() as session_manager:
        concept_payments = ConceptPaymentRepository(
            session_manager
        ).get_concept_payment(filter_billing)
        return Ok((concept_payments))
