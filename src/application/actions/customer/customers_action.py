from result import Ok, Err
import pendulum
from domain.utils.constants import TZ
from domain.utils.constants import ErrorCode
from domain.entities.customers.customers import Customers
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_name_regimenfiscal import (
    CustomerNameRegimenFiscal,
)
from domain.entities.filter import FilterBilling, UpdateCustomer
from infrastructure.session_manager import SessionManager
from domain.repositories.customer.customers import (
    CustomerRepository,
    CustomerNameRepository,
    CustomerNameRegimenRepository,
    CustomerAddressRepository,
)
from datetime import datetime
from domain.utils.replace_to_str import replace_to_str
from domain.entities.filter import FilterBilling, UpdateCustomer
from domain.utils.replace_to_str import replace_to_str
from application.actions.custom_action import register_action

USER_ACTIONS  = "JESS"

@register_action("billing-collect-customer-create-in")
def customer_create_in(information, context):
    with SessionManager() as session_manager:
        data_customer = Customers(**information)
        data_customer_name = CustomerNames(**information.get("customer_names"))
        data_customer_regimenfiscal = CustomerNameRegimenFiscal(
            **information.get("customer_names").get("customer_name_regimenfiscal")
        )
        data_customer_addresss = CustomerAddress(
            **information.get("customer_names").get("customers_address")
        )
        customer_repository = CustomerRepository(session_manager)
        data_customer.updated_by = USER_ACTIONS
        data_customer.created_by = USER_ACTIONS
        data_customer.created_at = pendulum.now(tz=TZ)
        data_customer.updated_at = pendulum.now(tz=TZ)
        customer_repository.customer_add(data_customer)
        customer_name_repository = CustomerNameRepository(session_manager)
        data_customer_name.updated_by = USER_ACTIONS
        data_customer_name.created_by = USER_ACTIONS
        data_customer_name.created_at = pendulum.now(tz=TZ)
        data_customer_name.updated_at = pendulum.now(tz=TZ)
        customer_name_repository.customer_name_add(data_customer_name)
        customer_name_regimen_repository = CustomerNameRegimenRepository(
            session_manager
        )
        data_customer_regimenfiscal.updated_by = USER_ACTIONS
        data_customer_regimenfiscal.created_by = USER_ACTIONS
        data_customer_regimenfiscal.created_at = pendulum.now(tz=TZ)
        data_customer_regimenfiscal.updated_at = pendulum.now(tz=TZ)
        customer_name_regimen_repository.customer_regimen_add(
            data_customer_regimenfiscal
        )
        customer_address_repository = CustomerAddressRepository(session_manager)
        data_customer_addresss.updated_by = USER_ACTIONS
        data_customer_addresss.created_by = USER_ACTIONS
        data_customer_addresss.created_at = pendulum.now(tz=TZ)
        data_customer_addresss.updated_at = pendulum.now(tz=TZ)
        customer_address_repository.customer_address_add(data_customer_addresss)

        return Ok("Customer created")


@register_action("billing-collect-customer-list-in")
def get_customer_list(_filtersbilling, context):

    filtersbilling = FilterBilling(**_filtersbilling)
    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager=session_manager)
        customers = customer_repo.apply_customer_filters(filters=filtersbilling)
        if not customers:
            return Err(ErrorCode.WITHOUT_INFORMATION)
        else:
            customer_data = [customer.dict() for customer in customers]
            if not customer_data:
                return []

            return Ok(f"Se encuentra el dato {customer_data}")


@register_action("billing-collect-customer-search-in")
def search_customer_action(_filtersbilling, context):
    filters = FilterBilling(**_filtersbilling)

    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager)
        search_results = customer_repo.search_customers(
            name=filters.name, rfc=filters.rfc, short_name=filters.short_name
        )

        if not search_results:
            return Err(ErrorCode.WITHOUT_INFORMATION.value)

        formatted_results = [
            replace_to_str(customer.dict()) for customer in search_results
        ]

        return Ok(formatted_results)
