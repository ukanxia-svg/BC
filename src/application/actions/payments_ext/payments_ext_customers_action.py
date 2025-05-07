from result import Ok
from application.actions.custom_action import register_action
from domain.repositories.customer.customers import CustomerRepository
from infrastructure.session_manager import SessionManager


@register_action("billing-collect.payments-ext-customers.list.in")
def list_customers_for_external_payments(data, context):
    with SessionManager() as session:
        customers_repository = CustomerRepository(session)
        print(context["filters"])
        result = customers_repository.get_customers_for_external_payments({}, 10)
        
        return Ok(result)
    