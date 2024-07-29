from result import Ok, Err
import logging
from sqlalchemy.exc import IntegrityError
import pendulum
import json
from domain.entities.customers.customer_address_preference import CustomerAddressPreference
from domain.entities.customers.customer_names_preference import CustomerNamesPreferences
from domain.entities.customers.shared_customers import SharedCustomers
from domain.utils.constants import TZ
from domain.utils.constants import ErrorCode
from domain.entities.customers.customers import CustomerAccounts, CustomerRegister, Customers
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_name_regimenfiscal import (
    CustomerNameRegimenFiscal,
)
from domain.entities.filter import FilterBilling, UpdateCustomer
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager
from domain.repositories.customer.customers import (
    CustomerAccountRepository,
    CustomerAddressPreferenceRepository,
    CustomerNamesPreferencesRepository,
    CustomerRepository,
    CustomerNameRepository,
    CustomerNameRegimenRepository,
    CustomerAddressRepository,
    SharedCustomerRepository,
)
from domain.utils.replace_to_str import replace_to_str
from domain.entities.filter import FilterBilling, UpdateCustomer
from application.actions.custom_action import register_action

logger = logging.getLogger(__name__)

@register_action("negotiation.customers.created") 
def customer_create_in(information, context):
    with SessionManager() as session_manager:
        usuario = context["email"]
        customer = information['customer']

        json = CustomerRegister(**information)
     
        for item in json.customer_accounts:
            lista_customer_accounts = item

        customer = deep_type_to_string(json.customer)
     
        data_customer = Customers(**customer)
        data_customer_account = lista_customer_accounts
        
        customer_repository = CustomerRepository(session_manager)
        data_customer.updated_by = usuario
        data_customer.created_by = usuario
        data_customer.created_at = pendulum.now(tz=TZ)
        data_customer.updated_at = pendulum.now(tz=TZ)
        customer_repository.customer_add(data_customer)
        customer_account_repository = CustomerAccountRepository(session_manager)
        data_customer_account.created_by = usuario
        data_customer_account.updated_by = usuario
        data_customer_account.created_at = pendulum.now(tz=TZ)
        data_customer_account.updated_at = pendulum.now(tz=TZ) 
        customer_account_repository.customer_accounts_add(data_customer_account)

        if 'shared_customer' in information:
            shared_customer = information['shared_customer']
            shared_customer_repository = SharedCustomerRepository(session_manager)
            shared_customer = SharedCustomers(**shared_customer)
            shared_customer.created_by = usuario
            shared_customer.updated_by = usuario
            shared_customer.created_at = pendulum.now(tz=TZ)
            shared_customer.updated_at = pendulum.now(tz=TZ)
            shared_customer_repository.shared_customer_add(shared_customer)

        return Ok("Customer created")

# cliente actualizado
@register_action("negotiation.customers.updated")
def customer_update(information, context):
    with SessionManager() as session_manager:
        usuario = context["email"]
        customer = information['customer']
        shared_customer = information['shared_customer']
        
        json = CustomerRegister(**information)
     
        for item in json.customer_accounts:
            lista_customer_accounts = item

        customer_repository = CustomerRepository(session_manager)
        customer = deep_type_to_string(json.customer)
     
        data_customer = Customers(**customer)
        data_customer_account = lista_customer_accounts
        
        data_customer.updated_by = usuario
        data_customer.created_by = usuario
        data_customer.updated_at = pendulum.now(tz=TZ)
        customer_repository.update_customer(data_customer)

        customer_account_repository = CustomerAccountRepository(session_manager)
        data_customer_account.created_by = usuario
        data_customer_account.updated_by = usuario
        data_customer_account.created_at = pendulum.now(tz=TZ)
        data_customer_account.updated_at = pendulum.now(tz=TZ) 
        customer_account_repository.customer_accounts_update(data_customer_account)

        shared_customer_repository = SharedCustomerRepository(session_manager)
        shared_customer = SharedCustomers(**shared_customer)
        shared_customer.created_by = usuario
        shared_customer.updated_by = usuario
        shared_customer.created_at = pendulum.now(tz=TZ)
        shared_customer.updated_at = pendulum.now(tz=TZ)
        shared_customer_repository.shared_customer_update(shared_customer)

    return Ok("Customer updated")

# shared customer creado
@register_action("negotiation.shared-customer.created")
def shared_customer_create(information, context):
    with SessionManager() as session_manager:
        repository = SharedCustomerRepository(session_manager)
        shared_customer = SharedCustomers(**information)
        repository.shared_customer_add(shared_customer)

    return Ok("Shared customer created")

# shared-customer-updated

# razon social creada
@register_action("negotiation.customer-names-with-regimen.created") 
def customer_name_with_regimen(informacion, context):
    with SessionManager() as session_manager:
        usuario = context["email"]
        
        customer_name = informacion['customer_name']
        customer_name_regimen = informacion['customer_name_regimen']


        if 'name' in customer_name:
            customer_name['customer_name'] = customer_name.pop('name')

        informacion['customer_name'] = customer_name

        for item in customer_name_regimen:
            lista_customer_regimen = item

        CustomerAndRegimen = CustomerNames(**informacion['customer_name'])
        customer_name_regimen = lista_customer_regimen

        if 'customer_names_regimen_id' in customer_name_regimen:
            customer_name_regimen['customer_name_regimenfiscal_id'] = customer_name_regimen.pop('customer_names_regimen_id')

        customer_name_regimen_fiscal = customer_name_regimen

        customer_name_regimen = CustomerNameRegimenFiscal(**customer_name_regimen_fiscal)

        CustomerAndRegimen.created_by = usuario
        CustomerAndRegimen.created_at = pendulum.now(tz=TZ)

        customer_name_regimen.created_by = usuario
        customer_name_regimen.created_at = pendulum.now(tz=TZ)

        data_customerNames = CustomerNameRepository(session_manager)
        data_customer_name_regimen = CustomerNameRegimenRepository(session_manager)

        data_customerNames.customer_name_add(CustomerAndRegimen)
        data_customer_name_regimen.customer_regimen_add(customer_name_regimen)
    
        return Ok("Customer name created")

# customer_name_with_regimen updated
@register_action("negotiation.customer-names-with-regimen.updated")
def customer_address_create(information, context):
    with SessionManager() as session_manager:
        usuario = context["email"]
        customer_name = information['customer_name']
        customer_name_regimen = information['customer_name_regimen']

        if 'name' in customer_name:
            customer_name['customer_name'] = customer_name.pop('name')

        information['customer_name'] = customer_name

        for item in customer_name_regimen:
            lista_customer_regimen = item

        CustomerAndRegimen = CustomerNames(**information['customer_name'])
        customer_name_regimen = lista_customer_regimen

        if 'customer_names_regimen_id' in customer_name_regimen:
            customer_name_regimen['customer_name_regimenfiscal_id'] = customer_name_regimen.pop('customer_names_regimen_id')

        customer_name_regimen_fiscal = customer_name_regimen

        customer_name_regimen = CustomerNameRegimenFiscal(**customer_name_regimen_fiscal)

        CustomerAndRegimen.updated_by = usuario
        CustomerAndRegimen.updated_at = pendulum.now(tz=TZ)

        customer_name_regimen.updated_by = usuario
        customer_name_regimen.updated_at = pendulum.now(tz=TZ)

        data_customerNames = CustomerNameRepository(session_manager)
        data_customer_name_regimen = CustomerNameRegimenRepository(session_manager)

        data_customerNames.customer_name_update(CustomerAndRegimen)
        data_customer_name_regimen.customer_regimen_update(customer_name_regimen)
    return Ok("Customer name updated")

# razon social preferente (nueva y actualizar)
@register_action("negotiation.customer-name-preference.done")
def customer_name_preference_create(information, context):
    with SessionManager() as session_manager:
        repository = CustomerNamesPreferencesRepository(session_manager)
        customer_name_preference = CustomerNamesPreferences(**information)
        repository.customer_name_preference_add(customer_name_preference)
    return Ok("Customer name preference created/updated")

# direccion nueva
@register_action("negotiation.customer-address.created")
def customer_address_create(information, context):
    with SessionManager() as session_manager:
        customer_address = information
        customer_address['indoor_number'] = customer_address.pop('numinside')
        customer_address['outdoor_number'] = customer_address.pop('numoutside')
        data_customer_address = CustomerAddress(**customer_address)
        customer_address_repository = CustomerAddressRepository(session_manager)
        data_customer_address = customer_address_repository.fill_customer_address_name_fields(data_customer_address)
        customer_address_repository.customer_address_add(data_customer_address)
    return Ok("customer address created")

# direccion actualizada
@register_action("negotiation.customer-address.updated")
def customer_address_update(information, context):
    with SessionManager() as session_manager:
        customer_address = information
        customer_address['indoor_number'] = customer_address.pop('numinside')
        customer_address['outdoor_number'] = customer_address.pop('numoutside')
        data_customer_address = CustomerAddress(**customer_address)
        customer_address_repository = CustomerAddressRepository(session_manager)
        data_customer_address = customer_address_repository.fill_customer_address_name_fields(data_customer_address)
        customer_address_repository.customer_address_update(data_customer_address)
    return Ok("customer address updated")

# direccion preferente nueva
# direccion preferente actualizada
@register_action("negotiation.customer-address-preference.done")
def customer_address_preference(information, context):
    with SessionManager() as session_manager:
        repository = CustomerAddressPreferenceRepository(session_manager)
        customer_address_preference = CustomerAddressPreference(**information)
        repository.customer_adress_preference_add(customer_address_preference)
    return Ok("customer address preference created/updated")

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
    filters = FilterBilling(**data)
    try:
        with SessionManager() as session_manager:
            customer_repo = CustomerRepository(session_manager)
            search_and_list_customers_results = customer_repo.search_or_list_customers(filters)
        return Ok(search_and_list_customers_results)
    except IntegrityError as e:
        logger.error( f"Error de integridad de datos: {e}", stack_info=True, exc_info=True)
        return Err(ErrorCode.ERROR_INTEGRITY.value)
    
@register_action("billing-collect.customers-names-by-id.list.in")
def get_customers_names_by_id(data, context):
    with SessionManager() as session_manager:
        filters = FilterBilling(**data)
        customer_name_repo = CustomerRepository(session_manager)
        customer_names = customer_name_repo.get_customers_names_by_id(filters.customer_id)
        return Ok(customer_names)
    
@register_action("billing-collect.addresses-by-customer-name-id.list.in")
def get_addresses_by_customer_name_id(data, context):
    with SessionManager() as session_manager:
        filters = UpdateCustomer(**data)
        customer_name_repo = CustomerRepository(session_manager)
        customer_names = customer_name_repo.get_addresses_by_customer_name_id(filters.customer_name_id)
        return Ok(customer_names)
    

