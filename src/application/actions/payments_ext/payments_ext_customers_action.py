from result import Ok
from application.actions.custom_action import register_action
from domain.repositories.customer.customers import CustomerRepository
from infrastructure.utils.context import convert_proto_filters_to_dict, convert_proto_pagination_to_dict
from infrastructure.session_manager import SessionManager


@register_action("billing-collect.payments-ext-customers.list.in")
def list_customers_for_external_payments(data, context):
    with SessionManager() as session:
        customers_repository = CustomerRepository(session)
        
        filters = convert_proto_filters_to_dict(context.get("filters"))
        pagination  = convert_proto_pagination_to_dict(context.get("pagination"))
                        
        result = customers_repository.get_customers_for_external_payments(filters, pagination)
                
        return Ok(result)
