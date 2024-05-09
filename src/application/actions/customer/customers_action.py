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
    CustomerNamesPreferencesRepository,
    CustomerAddressPreferenceRepository,
)
from domain.utils.replace_to_str import replace_to_str
from domain.entities.filter import FilterBilling, UpdateCustomer
from application.actions.custom_action import register_action


@register_action("billing-collect.customer.create.in")
def customer_create_in(information, context):
    with SessionManager() as session_manager:
        usuario = context["email"]
        data_customer = Customers(**information)
        data_customer_name = CustomerNames(**information.get("customer_names"))
        data_customer_regimenfiscal = CustomerNameRegimenFiscal(
            **information.get("customer_names").get("customer_name_regimenfiscal")
        )
        data_customer_addresss = CustomerAddress(
            **information.get("customer_names").get("customers_address")
        )
        customer_repository = CustomerRepository(session_manager)
        data_customer.updated_by = usuario
        data_customer.created_by = usuario
        data_customer.created_at = pendulum.now(tz=TZ)
        data_customer.updated_at = pendulum.now(tz=TZ)
        customer_repository.customer_add(data_customer)
        customer_name_repository = CustomerNameRepository(session_manager)
        data_customer_name.updated_by = usuario
        data_customer_name.created_by = usuario
        data_customer_name.created_at = pendulum.now(tz=TZ)
        data_customer_name.updated_at = pendulum.now(tz=TZ)
        customer_name_repository.customer_name_add(data_customer_name)
        customer_name_regimen_repository = CustomerNameRegimenRepository(
            session_manager
        )
        data_customer_regimenfiscal.updated_by = usuario
        data_customer_regimenfiscal.created_by = usuario
        data_customer_regimenfiscal.created_at = pendulum.now(tz=TZ)
        data_customer_regimenfiscal.updated_at = pendulum.now(tz=TZ)
        customer_name_regimen_repository.customer_regimen_add(
            data_customer_regimenfiscal
        )
        customer_address_repository = CustomerAddressRepository(session_manager)
        data_customer_addresss.updated_by = usuario
        data_customer_addresss.created_by = usuario
        data_customer_addresss.created_at = pendulum.now(tz=TZ)
        data_customer_addresss.updated_at = pendulum.now(tz=TZ)
        customer_address_repository.customer_address_add(data_customer_addresss)

        return Ok("Customer created")


@register_action("billing-collect.customer.list.in")
def get_customer_list(_filtersbilling, context):

    filters = FilterBilling(**_filtersbilling)
    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager=session_manager)
        search_term = (
            filters.search_customer if hasattr(filters, "search_customer") else None
        )
        customers = customer_repo.apply_customer_filters(search_customer=search_term)
        formatted_results = [replace_to_str(customer.dict()) for customer in customers]

        return Ok(formatted_results)


@register_action("billing-collect.customer.search.in")
def search_customer_action(_filtersbilling, context):
    filters = FilterBilling(**_filtersbilling)

    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager)
        search_results = customer_repo.search_customers(name=filters.search_customer)

        formatted_results = [replace_to_str(customer) for customer in search_results]

        return Ok(formatted_results)


@register_action("billing-collect.customer.list-all.in")
def get_list_all_customers(data, context):
    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager)
        search_results = customer_repo.list_all_customers()

        formatted_results = [replace_to_str(customer) for customer in search_results]

        return Ok(formatted_results)
    
@register_action("billing-collect.customer.search-and-list-all.in")
def get_search_or_list_customers(data, context):
    search_customer = data.get('search_customer', None)
    preferential = data.get('preferential', False)

    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager)
        search_and_list_customers_results = customer_repo.search_or_list_customers(search_customer=search_customer, preferential=preferential)
        formatted_results = [replace_to_str(customer) for customer in search_and_list_customers_results]

        return Ok(formatted_results)
    

